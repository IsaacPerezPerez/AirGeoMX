"""Ensayo multisitio local v1: CPU, sin red, k=5/p=2 inmutables."""
import argparse
import collections
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import sys
from modelos import estimar
from preflight import integrity, freeze, tests, contrast_lists, dump, sha
from protocolo import reproducir_geometria as geo

BASE = Path(__file__).resolve().parent
MODELS = ['NN','IDW_p2']


def event(output, phase):
    with (output/'registro_fases.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps({'fase':phase,'fecha_UTC':datetime.now(timezone.utc).isoformat()})+'\n')


def write_csv(path, rows):
    geo.write_csv(path,rows)


def metrics_for(rows, model):
    key = 'error_NN_ppm' if model == 'NN' else 'error_IDW_ppm'
    errors = [r[key] for r in rows if r[key] is not None]
    n = len(errors)
    return {'n':n,'MAE_ppm':math.fsum(abs(e) for e in errors)/n if n else None,
            'RMSE_ppm':math.sqrt(math.fsum(e*e for e in errors)/n) if n else None,
            'sesgo_ppm':math.fsum(errors)/n if n else None}


def predict(data, keys, xy, cfg, rules, version, indexed):
    rows, donor_rows = [], []
    for target in rules['objetivos']:
        for day,hour in keys:
            key = (day,hour)
            donors = {c:data[c][key]['valor'] for c in rules['estaciones'] if c != target}
            assert target not in donors
            # Ninguna observación objetivo se pasa al estimador.
            result = estimar(target,donors,xy,rules,cfg['k_principal'],cfg['modelos']['IDW']['p'])
            prior = indexed[target,day,hour]
            assert ';'.join(c for d,c in result['elegidos']) == prior['donantes_seleccionados']
            assert int(result['emitir']) == int(prior['emision_posible'])
            # La referencia se adjunta DESPUÉS de finalizar ambas estimaciones.
            reference_record = data[target][key]
            observation = reference_record['valor']
            reference = geo.numeric(observation)
            evaluable = result['emitir'] and reference
            emit_no_ref = result['emitir'] and not reference
            trace = []
            for order,(distance,code) in enumerate(result['elegidos'],1):
                item={'estacion':code,'id_original':data[code][key]['id'],
                      'concentracion_ppm':donors[code],'distancia_m':distance,
                      'peso_IDW':result['pesos_IDW'][code] if result['emitir'] else None,
                      'peso_NN':result['pesos_NN'][code] if result['emitir'] else None}
                trace.append(item)
                donor_rows.append({'objetivo':target,'fecha':day,'hora':hour,'orden':order,
                    **item,'emision':int(result['emitir']),
                    'motivo_abstencion':'' if result['emitir'] else result['clase']})
            e_nn = result['estimacion_NN']-observation if evaluable else None
            e_idw = result['estimacion_IDW']-observation if evaluable else None
            rows.append({'version':version,'protocolo':cfg['protocolo_id'],'objetivo':target,
                'id_objetivo_original':reference_record['id'],'fecha':day,'hora':hour,
                'etiqueta_original':f'{day} {hour:02}:00','hora00':int(hour==0),
                'donantes_disponibles':';'.join(c for d,c in result['ranking']),
                'donantes_seleccionados':';'.join(c for d,c in result['elegidos']),
                'n_donantes_seleccionados':len(result['elegidos']),
                'donantes_distancias_pesos_json':json.dumps(trace,ensure_ascii=False,separators=(',',':'),allow_nan=False),
                'clase_geometrica':result['clase'],'margen_minimo_aristas_m':result['margen_m'],
                'area_envolvente_m2':result['area_m2'],'emision':int(result['emitir']),
                'evaluable':int(evaluable),'emision_sin_referencia':int(emit_no_ref),
                'abstencion':int(not result['emitir']),
                'motivo_abstencion':'' if result['emitir'] else result['clase'],
                'referencia_disponible':int(reference),'observacion_ppm':observation,
                'vecino_NN':result['vecino'], 'estimacion_NN_ppm':result['estimacion_NN'],
                'estimacion_IDW_ppm':result['estimacion_IDW'],
                'error_NN_ppm':e_nn,'error_IDW_ppm':e_idw})
    return rows, donor_rows


def summarize(rows, targets):
    coverage, metrics = [], []
    for target in targets:
        rr=[r for r in rows if r['objetivo']==target]
        counts=collections.Counter(r['motivo_abstencion'] for r in rr if r['abstencion'])
        references=sum(r['referencia_disponible'] for r in rr)
        emitted=sum(r['emision'] for r in rr);n=sum(r['evaluable'] for r in rr)
        cov={'objetivo':target,'etiquetas':len(rr),'referencias_disponibles':references,
             'emisiones':emitted,'evaluables':n,
             'emisiones_sin_referencia':sum(r['emision_sin_referencia'] for r in rr),
             'abstenciones':sum(r['abstencion'] for r in rr),
             'falta_k':counts['donantes_disponibles_menor_k'],
             'geometria_degenerada':counts['sin_geometria_suficiente'],
             'borde':counts['borde'],'exterior':counts['exterior'],
             'cobertura_emision_pct':emitted/len(rr)*100,'cobertura_evaluable_pct':n/len(rr)*100,
             'evaluables_sobre_referencias_pct':n/references*100 if references else None,
             'evaluables_hora00':sum(r['evaluable'] for r in rr if r['hora']==0)}
        coverage.append(cov)
        for model in MODELS:
            metrics.append({'objetivo':target,'modelo':model,**metrics_for(rr,model),
                'cobertura_evaluable_pct':cov['cobertura_evaluable_pct'],
                'aviso':'sin métricas: ninguna emisión' if not n else 'n=8: muestra muy limitada' if target=='MGH' else ''})
    members=[c['objetivo'] for c in coverage if c['evaluables']>0]
    partial={}
    for model in MODELS:
        mm=[m for m in metrics if m['modelo']==model and m['n']>0]
        partial[model]={key:math.fsum(m[key] for m in mm)/len(mm) for key in ['MAE_ppm','RMSE_ppm','sesgo_ppm']}
    summary={'unidad':'ppm','error':'estimacion-observacion',
        'macro_6_previsto':{'estado':'no_definido','motivo':'UIZ tiene n=0',
            'integrantes':targets,'peso_previsto_por_objetivo':1/6,
            'modelos':{model:{key:None for key in ['MAE_ppm','RMSE_ppm','sesgo_ppm']} for model in MODELS}},
        'macro_parcial_5_de_6':{'estado':'parcial_exploratorio','integrantes':members,
            'peso_por_objetivo':1/len(members),'modelos':partial,
            'advertencia':'MGH n=8 recibe el mismo peso que los objetivos con n=164; no es promedio de seis ni validación regional'},
        'metricas_agrupadas_pooled':'no_calculadas',
        'totales_casos_objetivo_etiqueta':{k:sum(c[k] for c in coverage) for k in ['etiquetas','emisiones','evaluables','emisiones_sin_referencia','abstenciones']}}
    return coverage,metrics,summary


def postcheck(rows, donor_rows, cfg):
    nn={(r['objetivo'],r['fecha'],r['hora']) for r in rows if r['error_NN_ppm'] is not None}
    idw={(r['objetivo'],r['fecha'],r['hora']) for r in rows if r['error_IDW_ppm'] is not None}
    assert nn == idw and len(nn)==664
    assert len(rows)==1008 and len({(r['objetivo'],r['fecha'],r['hora']) for r in rows})==1008
    for r in rows:
        trace=json.loads(r['donantes_distancias_pesos_json'])
        assert all(d['estacion'] != r['objetivo'] for d in trace)
        if r['emision']:
            assert len(trace)==5 and r['clase_geometrica']=='interior'
            assert abs(math.fsum(d['peso_IDW'] for d in trace)-1)<1e-14
            assert math.fsum(d['peso_NN'] for d in trace)==1.
            assert min(d['concentracion_ppm'] for d in trace)-1e-15<=r['estimacion_IDW_ppm']<=max(d['concentracion_ppm'] for d in trace)+1e-15
        else:
            assert r['estimacion_NN_ppm'] is None and r['estimacion_IDW_ppm'] is None
            assert all(d['peso_IDW'] is None and d['peso_NN'] is None for d in trace)
        if not r['evaluable']:
            assert r['error_NN_ppm'] is None and r['error_IDW_ppm'] is None
    return {'filas_predicciones':len(rows),'filas_donantes_y_pesos':len(donor_rows),
        'casos_evaluables_NN_IDW_identicos':len(nn),'objetivo_ausente_de_donantes':True,
        'abstenciones_sin_prediccion_ni_pesos':True,'sin_referencia_sin_error':True,
        'pesos_normalizados_y_predicciones_acotadas':True,
        'hora00_evaluables':sum(r['evaluable'] for r in rows if r['hora']==0)}


def report(output,version,coverage,metrics,summary,checks):
    def number(v):return '—' if v is None else f'{v:.6f}'
    table='| Objetivo | Modelo | n | Cobertura evaluable | MAE ppm | RMSE ppm | Sesgo ppm |\n|---|---|---:|---:|---:|---:|---:|\n'
    for r in metrics:
        table+='| '+ ' | '.join([r['objetivo'],r['modelo'],str(r['n']),f"{r['cobertura_evaluable_pct']:.2f} %"]+[number(r[k]) for k in ['MAE_ppm','RMSE_ppm','sesgo_ppm']])+' |\n'
    coverage_table='| Objetivo | Emisiones | Evaluables | Sin referencia | Abstenciones |\n|---|---:|---:|---:|---:|\n'
    for r in coverage:
        coverage_table+='| '+' | '.join([r['objetivo']]+[str(r[k]) for k in ['emisiones','evaluables','emisiones_sin_referencia','abstenciones']])+' |\n'
    wins={}
    for key in ['MAE_ppm','RMSE_ppm']:
        wins[key]={}
        for model in MODELS:
            wins[key][model]=[t for t in summary['macro_parcial_5_de_6']['integrantes']
                if next(m[key] for m in metrics if m['objetivo']==t and m['modelo']==model)<
                   next(m[key] for m in metrics if m['objetivo']==t and m['modelo']!=model)]
    partial=summary['macro_parcial_5_de_6']['modelos']
    partial_table='| Modelo | MAE ppm | Media de RMSE ppm | Sesgo ppm |\n|---|---:|---:|---:|\n'
    for model in MODELS:
        partial_table+='| '+' | '.join([model]+[number(partial[model][k]) for k in ['MAE_ppm','RMSE_ppm','sesgo_ppm']])+' |\n'
    without=[{'objetivo':r['objetivo'],'fecha':r['fecha'],'hora':r['hora']} for r in checks['rows_without_reference']]
    text=f'''# AirGeoMX — ejecución multisitio local v1

Versión ejecutada: `{version}`. O₃ en ppm, 1–7/07/2023. Cinco donantes disponibles más cercanos, objetivo retirado por separado, soporte estrictamente interior. NN e IDW p=2 sin ajuste; configuración original conservada byte a byte.

## Resultados y alcance

{table}
Sesgo positivo significa sobreestimación media; negativo, subestimación. **UIZ no tiene métricas ni predicciones. MGH sólo tiene ocho casos (4.76 % de 168)** y no permite una conclusión estable para toda la estación. Las otras cuatro estaciones tienen 164 casos cada una (97.62 %).

Menor MAE: NN en {', '.join(wins['MAE_ppm']['NN']) or 'ningún objetivo'}; IDW en {', '.join(wins['MAE_ppm']['IDW_p2']) or 'ningún objetivo'}. Menor RMSE: NN en {', '.join(wins['RMSE_ppm']['NN']) or 'ningún objetivo'}; IDW en {', '.join(wins['RMSE_ppm']['IDW_p2']) or 'ningún objetivo'}. Esta comparación se limita a los mismos casos de cada objetivo; no establece aceptabilidad operativa.

**El promedio previsto de seis objetivos permanece no definido por UIZ n=0.** Como resumen auxiliar, la siguiente tabla es exclusivamente el **promedio parcial de cinco objetivos: MER, IZT, MGH, CAM y CCA, peso 1/5 cada uno**. MGH recibe el mismo peso con ocho casos que cada estación con 164; esto limita la interpretación. La media de RMSE es media de los RMSE individuales. No se calcularon métricas pooled.

{partial_table}
## Cobertura y trazabilidad

{coverage_table}
Total de casos objetivo–etiqueta: **667 emisiones, 664 evaluables, tres emisiones sin referencia y 341 abstenciones sobre 1008**. No son 1008 instantes independientes. Abstenciones: 18 por menos de cinco donantes, 323 por objetivo exterior; sin borde ni degeneración con cinco disponibles. Emisiones sin referencia: `{json.dumps(without,ensure_ascii=False)}`. Se conservaron sus estimaciones sin errores. Los nulos no se imputaron; cero publicado sigue siendo un dato.

Las 1008 decisiones, selección ordenada de donantes, distancias, márgenes, disponibilidad de referencia, 664 evaluables y tres emisiones sin referencia coincidieron exactamente con las listas del protocolo, antes de emitir predicciones. La implementación pasó 28 pruebas sintéticas de modelos y 15 de las reglas conservadas. Se guardaron versión, hashes, instantánea de código/configuración y registro de fases antes de calcular errores. El estimador sólo recibe donantes; la concentración objetivo se adjunta después. Ambos modelos comparten los 664 casos evaluables.

`predicciones.csv` conserva 1008 filas, incluidas las 341 abstenciones; contiene referencia, estimaciones, errores y JSON de valores, distancias, pesos e identificadores originales de donantes. `donantes_y_pesos.csv` permite revisar cada donante sin interpretar JSON; pesos vacíos en abstenciones. `metricas_objetivo.csv`, `cobertura_objetivo.csv` y `resumen_metricas.json` conservan precisión completa y denominadores. Las figuras resumen errores y cobertura, señalando UIZ y MGH.

## Limitaciones y reproducción

Se mantienen fechas y horas originales, incluidas las 00: **{checks['hora00_evaluables']} casos objetivo–etiqueta evaluables en medianoche**. Se supone reloj común por etiqueta; sincronización física, huso y asignación de medianoche no están demostrados. No se convirtieron a UTC ni se desplazaron registros. Las coordenadas se usan en el plano métrico fijado; datum y vigencia histórica siguen pendientes.

Una semana previamente inspeccionada, ubicaciones retenidas con cobertura desigual y dependencia temporal/espacial no validan todos los municipios sin estación, promedios municipales ni toda la ZMVM. La envolvente no garantiza proximidad física suficiente ni precisión. No se ajustaron k, p, distancias, empates o geometría después de los errores. No se descargaron mediciones ni se modificaron ensayo 01 o demo.

El ZIP incluye el paquete original, datos, reglas, listas, código CPU, pruebas, instantánea previa, resultados y figuras. Véase README para la reproducción local en Windows/Linux. La configuración con campos históricos `predicciones_ejecutadas=false` pertenece al protocolo previo y se conserva sin alterar; el resultado de esta ejecución figura en `ejecucion.json`.

**Siguiente tarea única:** reproducir este paquete y contrastar predicciones, métricas y listas con los archivos entregados, sin cambiar parámetros ni descargar datos.
'''
    (output/'Informe_Multisitio_Local_v1.md').write_text(text,encoding='utf-8')


def run(output, figures=True, verify_only=False):
    output.mkdir(parents=True,exist_ok=True)
    event(output,'inicio_integridad')
    cfg,rules,coords,input_count=integrity(BASE)
    version=freeze(BASE,output)
    event(output,'codigo_y_configuracion_congelados')
    test_results=tests(BASE,output)
    data,keys,xy,indexed,prior=contrast_lists(BASE,output,cfg,rules,coords,input_count,test_results)
    event(output,'pruebas_y_listas_exactas_aprobadas_antes_de_evaluar')
    print('Versión:',version['version'],flush=True)
    print('PREVIO OK: 1008 listas exactas; 667 emisiones, 664 evaluables, 341 abstenciones.',flush=True)
    if verify_only:return
    rows,donor_rows=predict(data,keys,xy,cfg,rules,version['version'],indexed)
    checks=postcheck(rows,donor_rows,cfg)
    coverage,metrics,summary=summarize(rows,rules['objetivos'])
    write_csv(output/'predicciones.csv',rows)
    write_csv(output/'donantes_y_pesos.csv',donor_rows)
    write_csv(output/'metricas_objetivo.csv',metrics)
    write_csv(output/'cobertura_objetivo.csv',coverage)
    dump(output/'resumen_metricas.json',summary)
    dump(output/'validacion_posterior.json',checks)
    checks_for_report=dict(checks,rows_without_reference=[r for r in rows if r['emision_sin_referencia']])
    report(output,version['version'],coverage,metrics,summary,checks_for_report)
    figure_versions={}
    if figures:
        import figuras
        figuras.crear(output,metrics,coverage,rules['objetivos'])
        import matplotlib,numpy
        figure_versions={'matplotlib':matplotlib.__version__,'numpy':numpy.__version__}
    event(output,'predicciones_errores_y_resultados_guardados')
    dump(output/'ejecucion.json',{'version':version['version'],'python':platform.python_version(),
        'dependencias_figuras':figure_versions,'protocolo':cfg['protocolo_id'],
        'configuracion_sha256':sha(BASE/'configuracion_protocolo_v1.json'),
        'predicciones_ejecutadas':True,'errores_calculados':True,'ajustes_posteriores':False,
        'sin_red':True,'CPU':True,'temporal':cfg['temporal'],
        'resultados':summary,'conteos':coverage})
    print(json.dumps(metrics,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--salida',type=Path,default=BASE/'resultados')
    parser.add_argument('--sin-figuras',action='store_true',help='Sólo biblioteca estándar: mismas predicciones y métricas')
    parser.add_argument('--solo-verificar',action='store_true',help='Congelar, probar y contrastar listas, sin emitir ni evaluar')
    args=parser.parse_args()
    run(args.salida,not args.sin_figuras,args.solo_verificar)

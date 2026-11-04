"""Contraste de cobertura previa y recálculo independiente de casos muestreados."""
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import random

from evaluar import HERE, ROOT, setup, load_base, read_csv
from modelos import estimar

def main():
    cfg,stations,decisions,rules,xy=setup()
    unsigned={k:v for k,v in cfg.items() if k!='firma_sha256'}
    signature=hashlib.sha256(json.dumps(unsigned,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    assert signature==cfg['firma_sha256']
    values,ids=load_base(stations)
    previous={(r['mes'],r['estacion_uid']):r for r in read_csv(ROOT/'diagnostico_red_anual_2023/objetivos_observados_mes.csv')}
    station_index={s['uid']:j for j,s in enumerate(stations)}
    byuid={s['uid']:s for s in stations}
    rows=[];matches=0;cross_red=0;cross_source=0
    for month in range(1,13):
        path=HERE/'bloques'/f'2023-{month:02d}'/'predicciones.csv'
        bystation={s['uid']:[] for s in stations}
        for r in read_csv(path):
            bystation[r['objetivo_uid']].append(r)
            if r['evaluable']=='1':
                trace=json.loads(r['donantes_json'])
                cross_red+=any(byuid[d['uid']]['red']!=byuid[r['objetivo_uid']]['red'] for d in trace)
                cross_source+=any(byuid[d['uid']]['fuente']!=byuid[r['objetivo_uid']]['fuente'] for d in trace)
        for uid,rr in bystation.items():
            old=previous[(f'2023-{month:02d}',uid)]
            assert len(rr)==int(old['horas'])
            assert sum(int(r['referencia_disponible']) for r in rr)==int(old['observadas'])
            assert sum(int(r['emision']) for r in rr)==int(old['soporte_sin_usar_objetivo'])
            assert sum(int(r['evaluable']) for r in rr)==int(old['observadas_con_soporte'])
            for state,field in [('donantes_disponibles_menor_k','abstencion_falta_5'),
                                ('borde','abstencion_borde'),('sin_geometria_suficiente','abstencion_degenerada'),
                                ('exterior','abstencion_exterior')]:
                assert sum(r['motivo_abstencion']==state for r in rr)==int(old[field])
            matches+=1
            rng=random.Random(2023+month*100+station_index[uid])
            for r in rng.sample(rr,min(4,len(rr))):rows.append(r)
    codes=[s['codigo'] for s in stations]
    checked=0
    for r in rows:
        i=(date.fromisoformat(r['fecha'])-date(2023,1,1)).days*24+int(r['hora'])
        j=station_index[r['objetivo_uid']]
        target=codes[j]
        donors={codes[k]:float(values[i,k]) if math.isfinite(values[i,k]) else None
                for k in range(32) if k!=j}
        result=estimar(target,donors,xy,rules)
        selected=[next(s['uid'] for s in stations if s['codigo']==c) for d,c in result['elegidos']]
        assert selected==r['seleccionados_uid'].split(';') if selected else not r['seleccionados_uid']
        assert result['clase']==r['clase_geometrica'] and int(result['emitir'])==int(r['emision'])
        trace=json.loads(r['donantes_json'])
        assert len(trace)==len(result['elegidos'])
        for item,(d,c) in zip(trace,result['elegidos']):
            assert item['codigo']==c and math.isclose(item['distancia_m'],d,abs_tol=1e-10)
            if result['emitir']:
                assert math.isclose(item['peso_idw_p2'],result['pesos_IDW'][c],abs_tol=1e-14)
        if result['emitir']:
            assert math.isclose(float(r['pred_nn_ppm']),result['estimacion_NN'],abs_tol=1e-14)
            assert math.isclose(float(r['pred_idw_p2_ppm']),result['estimacion_IDW'],abs_tol=1e-14)
        else:
            assert r['pred_nn_ppm']==r['pred_idw_p2_ppm']==''
        checked+=1
    report={'comparaciones_objetivo_mes_con_diagnostico_previo':matches,
        'casos_recalculados_con_estimador_comprobado':checked,
        'evaluables_con_algun_donante_de_otra_red':cross_red,
        'evaluables_con_algun_donante_de_otra_fuente':cross_source,
        'firma_configuracion_valida':True,
        'identidad_objetivo_excluida':True,'seleccion_pesos_y_abstenciones_concuerdan':True,
        'base_y_codigo_coinciden_con_configuracion_fijada':True}
    out=HERE/'resultados'/'verificacion.json'
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()

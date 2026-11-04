"""Fija la configuración antes de cualquier predicción; nunca sobrescribe."""
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def main():
    out=HERE/'configuracion_fijada.json'
    if out.exists():
        raise FileExistsError(out)
    sources={'base':'base_anual_2023/base_o3_2023.csv',
             'decisiones':'diagnostico_red_anual_2023/decisiones_estaciones.csv',
             'red':'diagnostico_red_anual_2023/configuracion_red.json',
             'reglas':'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json'}
    code={'evaluador':'evaluacion_anual_o3_2023_v1/evaluar.py',
          'modelo_comprobado':'AirGeoMX_Multisitio_Local_Ejecucion_v1/modelos.py',
          'geometria_comprobada':'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reproducir_geometria.py'}
    network=json.loads((ROOT/sources['red']).read_text(encoding='utf-8'))
    with (ROOT/sources['decisiones']).open(encoding='utf-8-sig',newline='') as f:
        decisions={r['estacion_uid']:r for r in csv.DictReader(f)}
    stations=[{'uid':uid,'codigo':decisions[uid]['codigo'],'red':decisions[uid]['red'],
               'fuente':decisions[uid]['fuente_anual'],'latitud_ficha':decisions[uid]['latitud_ficha'],
               'longitud_ficha':decisions[uid]['longitud_ficha']} for uid in network['principal']]
    assert len(stations)==32 and len({s['codigo'] for s in stations})==32
    assert all(decisions[s['uid']]['decision']=='principal' for s in stations)
    config={'id':'AirGeoMX-O3-2023-principal32-NN-IDWp2-v1',
        'estado':'fijada_antes_de_predicciones_y_errores',
        'periodo':'2023-01-01/2023-12-31','estaciones':stations,
        'objetivos_uid':[s['uid'] for s in stations],
        'k':5,'p':2,'modelos':['NN','IDW_p2'],'parametros_ajustados_segun_errores':False,
        'seleccion':'excluir objetivo por UID antes de disponibilidad y orden; cinco donantes numericos finitos mas cercanos; misma emision para ambos modelos',
        'soporte':'interior estricto de envolvente convexa; no ampliar vecindario; sin radio maximo',
        'referencia':'consultar disponibilidad despues de fijar seleccion y emision; magnitud solo para error',
        'distancias_y_empates':'plano equirectangular, distancia completa; empate anclado al minimo restante <=1e-6 m y codigo ascendente; cero <=1e-6 m',
        'tolerancias':{'borde_m':0.01,'area_m2':0.0001,'empate_m':1e-6,'cero_m':1e-6},
        'temporal':{'clave':['fecha_publicada','hora_publicada'],'hora_00':'incluida_sin_desplazar',
            'reloj_comun':'supuesto_no_verificado','utc':'sin_conversion',
            'comparaciones_entre_redes':'condicionadas_a_igualdad_de_intervalo_fisico_y_huso; no_verificados'},
        'unidad':'ppm','error':'prediccion menos observacion',
        'antecedente_inspeccionado':'2023-07-01/2023-07-14; mostrar separado de 2023-01-01/2023-06-30 y 2023-07-15/2023-12-31',
        'agregacion':'media de metricas por estacion evaluable con peso igual; pooled por observacion separado',
        'reserva':'configuracion desarrollada usando parte de julio; anual no completamente independiente',
        'sha256_insumos':{k:sha(ROOT/v) for k,v in sources.items()},
        'reglas_sha256':sha(ROOT/sources['reglas']),
        'codigo':{k:{'ruta':v,'sha256':sha(ROOT/v)} for k,v in code.items()}}
    signature=hashlib.sha256(json.dumps(config,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    config['firma_sha256']=signature
    out.write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Configuración fijada',signature)

if __name__=='__main__':main()

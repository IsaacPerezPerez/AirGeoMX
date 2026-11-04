"""Agrega los 12 bloques completos sin reemplazar meses vacíos por error cero."""
import collections
import csv
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CONFIG=HERE/'configuracion_fijada.json'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)

def write_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

class Group:
    def __init__(self):
        self.c=collections.Counter();self.errors={'NN':[],'IDW_p2':[]};self.d1=[];self.d5=[]
    def add(self,r):
        self.c['etiquetas']+=1
        for field in ['referencia_disponible','emision','evaluable','emision_sin_referencia','abstencion']:
            self.c[field]+=int(r[field])
        if r['motivo_abstencion']:self.c[r['motivo_abstencion']]+=1
        if r['evaluable']=='1':
            self.d1.append(float(r['distancia_1_m']))
            self.d5.append(float(r['distancia_5_m']))
            self.errors['NN'].append(float(r['error_nn_ppm']))
            self.errors['IDW_p2'].append(float(r['error_idw_p2_ppm']))

def quantile(data,p):
    if not data:return None
    ordered=sorted(data);pos=(len(ordered)-1)*p;lo=int(pos);hi=min(lo+1,len(ordered)-1)
    return ordered[lo]+(ordered[hi]-ordered[lo])*(pos-lo)

def metric(errors):
    n=len(errors)
    return dict(n=n,MAE_ppm=math.fsum(abs(e) for e in errors)/n if n else None,
        RMSE_ppm=math.sqrt(math.fsum(e*e for e in errors)/n) if n else None,
        sesgo_ppm=math.fsum(errors)/n if n else None)

def metric_rows(groups,stations,scope):
    rows=[];coverage=[];distances=[]
    names=([f'2023-{m:02d}' for m in range(1,13)] if scope=='mes' else
           ['anual'] if scope=='anual' else ['julio_inspeccionado','resto_ano'])
    for name in names:
        for station in stations:
            uid=station['uid'];g=groups[(scope,name,uid)]
            base={'periodo':name,'objetivo_uid':uid,'codigo':station['codigo'],'red':station['red']}
            counts={key:g.c[key] for key in ['etiquetas','referencia_disponible','emision','evaluable',
                'emision_sin_referencia','abstencion','donantes_disponibles_menor_k',
                'sin_geometria_suficiente','borde','exterior']}
            coverage.append({**base,**counts,'cobertura_emision_pct':100*g.c['emision']/g.c['etiquetas'],
                'cobertura_evaluable_pct':100*g.c['evaluable']/g.c['etiquetas'],
                'evaluables_sobre_referencias_pct':100*g.c['evaluable']/g.c['referencia_disponible'] if g.c['referencia_disponible'] else None})
            distances.append({**base,'n_evaluable':len(g.d1),
                **{f'distancia_{i}_{q}_m':quantile(data,p) for i,data in [(1,g.d1),(5,g.d5)]
                   for q,p in [('min',0),('mediana',.5),('p95',.95),('max',1)]}})
            for model in ['NN','IDW_p2']:
                n=len(g.errors[model]);rows.append({**base,'modelo':model,**metric(g.errors[model]),
                    'muestra_pequena_n_menor_30':int(0<n<30),
                    'sin_casos':int(n==0)})
    return rows,coverage,distances

def summarize_group(groups,stations,period):
    out={}
    for model in ['NN','IDW_p2']:
        members=[s for s in stations if groups[('periodo',period,s['uid'])].errors[model]]
        mm=[metric(groups[('periodo',period,s['uid'])].errors[model]) for s in members]
        allerrors=[e for s in stations for e in groups[('periodo',period,s['uid'])].errors[model]]
        out[model]={'peso_igual_estacion':{'integrantes_uid':[s['uid'] for s in members],
            'estaciones_sin_evaluacion_uid':[s['uid'] for s in stations if s not in members],
            'estaciones_evaluables':len(members),
            'metricas':{k:math.fsum(x[k] for x in mm)/len(mm) if mm else None
                        for k in ['MAE_ppm','RMSE_ppm','sesgo_ppm']}},
            'agrupado_por_observaciones':metric(allerrors)}
    return out

def main():
    cfg=json.loads(CONFIG.read_text(encoding='utf-8'))
    stations=cfg['estaciones'];uids={s['uid'] for s in stations}
    groups=collections.defaultdict(Group);total=0
    for month in range(1,13):
        folder=HERE/'bloques'/f'2023-{month:02d}'
        pred=folder/'predicciones.csv';manifest=folder/'manifiesto.json'
        saved=json.loads(manifest.read_text(encoding='utf-8'))
        assert saved['configuracion_sha256']==cfg['firma_sha256'] and sha(pred)==saved['predicciones_sha256']
        seen=set();counts=collections.Counter()
        for r in read_csv(pred):
            uid=r['objetivo_uid'];key=(uid,r['fecha'],r['hora'])
            assert uid in uids and key not in seen and r['mes']==f'2023-{month:02d}'
            seen.add(key);total+=1
            assert int(r['emision'])+int(r['abstencion'])==1
            assert int(r['evaluable'])+int(r['emision_sin_referencia'])==int(r['emision'])
            assert (r['error_nn_ppm']!='')==(r['error_idw_p2_ppm']!='')==(r['evaluable']=='1')
            trace=json.loads(r['donantes_json'])
            assert all(d['uid']!=uid for d in trace)
            assert len(trace)==int(r['n_seleccionados'])
            if r['emision']=='1':
                assert len(trace)==5 and r['clase_geometrica']=='interior'
                assert abs(math.fsum(d['peso_idw_p2'] for d in trace)-1)<1e-12
                assert math.fsum(d['peso_nn'] for d in trace)==1
            else:
                assert not r['pred_nn_ppm'] and not r['pred_idw_p2_ppm']
            counts['filas']+=1
            for field in ['emisiones','evaluables','emisiones_sin_referencia','abstenciones']:
                source={'emisiones':'emision','evaluables':'evaluable','emisiones_sin_referencia':'emision_sin_referencia','abstenciones':'abstencion'}[field]
                counts[field]+=int(r[source])
            period='julio_inspeccionado' if '2023-07-01'<=r['fecha']<='2023-07-14' else 'resto_ano'
            for key in [('mes',r['mes'],uid),('anual','anual',uid),('periodo',period,uid)]:groups[key].add(r)
        days=31 if month in (1,3,5,7,8,10,12) else 30 if month in (4,6,9,11) else 28
        assert dict(counts)==saved['conteos'] and len(seen)==32*days*24
    assert total==32*8760
    output=HERE/'resultados';output.mkdir(exist_ok=True)
    for scope,prefix in [('mes','mensual'),('anual','anual'),('periodo','periodos')]:
        m,c,d=metric_rows(groups,stations,scope)
        write_csv(output/f'metricas_{prefix}.csv',m)
        write_csv(output/f'cobertura_{prefix}.csv',c)
        write_csv(output/f'distancias_{prefix}.csv',d)
    summaries={period:summarize_group(groups,stations,period) for period in ['julio_inspeccionado','resto_ano']}
    # El anual se agrega por estación independientemente de meses sin casos.
    annual={}
    for model in ['NN','IDW_p2']:
        members=[s for s in stations if groups[('anual','anual',s['uid'])].errors[model]]
        mm=[metric(groups[('anual','anual',s['uid'])].errors[model]) for s in members]
        pooled=[e for s in stations for e in groups[('anual','anual',s['uid'])].errors[model]]
        annual[model]={'peso_igual_estacion':{'integrantes_uid':[s['uid'] for s in members],
             'estaciones_sin_evaluacion_uid':[s['uid'] for s in stations if s not in members],
             'estaciones_evaluables':len(members),
             'metricas':{k:math.fsum(x[k] for x in mm)/len(mm) if mm else None for k in ['MAE_ppm','RMSE_ppm','sesgo_ppm']}},
             'agrupado_por_observaciones':metric(pooled)}
    summary={'configuracion_sha256':cfg['firma_sha256'],'filas':total,'unidad':'ppm',
        'anual':annual,'periodos':summaries,'nota':'julio 1-14 antecedente inspeccionado; resto del año separado; año completo no independiente'}
    (output/'resumen.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'filas':total,'anual':annual},ensure_ascii=False,indent=2))

if __name__=='__main__':main()

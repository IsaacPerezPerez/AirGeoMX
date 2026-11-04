"""Verifica predicciones trazables y resume interior/exterior por separado."""
import collections
import csv
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
V2=ROOT/"viabilidad_ridge_desnivel_2023_v2"
MODELS=("NN","IDW_p2","Ridge")

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:yield from csv.DictReader(f)

def write(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

v2=list(read(V2/"conteos_externos_estacion_mes_clase.csv"))
denoms=collections.defaultdict(int)
expected=collections.defaultdict(int)
for r in v2:
    key=(r["objetivo_uid"],r["mes"])
    denoms[key]+=int(r["referencias_numericas"])
    if r["clase_geometrica"] in ("interior","exterior"):
        expected[(r["clase_geometrica"],*key)]+=int(r["conjunto_elegible"])
station_info={r["objetivo_uid"]:(r["objetivo"],r["zona"]) for r in v2}
fits=list(read(HERE/"ajustes_externos_32.csv"))
fit_by_uid={r["externo_uid"]:r for r in fits}
assert len(fits)==len(fit_by_uid)==32
inner=list(read(HERE/"seleccion_interna_992.csv"))
assert len(inner)==992
for row in fits:
    fold=[r for r in inner if r["externo_uid"]==row["externo_uid"]]
    assert len(fold)==31
    assert sum(int(x["validacion_interior_n"])>0 for x in fold)==int(row["internos_evaluables"])
    scores=[]
    for field in ("MAE_lambda_0_01","MAE_lambda_0_1","MAE_lambda_1"):
        scores.append(sum(float(r[field]) for r in fold if r[field])/int(row["internos_evaluables"]))
    chosen=[0.01,0.1,1.0][min(range(3),key=lambda j:(scores[j],-[0.01,0.1,1.0][j]))]
    assert abs(chosen-float(row["lambda_elegida"]))<1e-12

all_output={}
for track,filename in [("interior","predicciones_interiores.csv"),("exterior","predicciones_exteriores_experimentales.csv")]:
    by_sm=collections.defaultdict(list)
    n=0;trunc=0
    for r in read(HERE/filename):
        uid=r["objetivo_uid"];month=r["fecha"][:7]
        assert r["clase_geometrica"]==track and uid in fit_by_uid
        donors=r["donantes_UID"].split(";")
        assert len(donors)==len(set(donors))==5 and uid not in donors
        w=[float(x) for x in r["pesos_IDW"].split(";")]
        o3=[float(x) for x in r["O3_donantes_ppm"].split(";")]
        z=[float(x) for x in r["z_donantes_m"].split(";")]
        assert len(w)==len(o3)==len(z)==5 and abs(sum(w)-1)<1e-12
        base=math.fsum(a*b for a,b in zip(w,o3))
        dz=float(r["z_objetivo_m"])-math.fsum(a*b for a,b in zip(w,z))
        assert abs(base-float(r["IDW_ppm"]))<1e-12
        assert abs(dz-float(r["delta_z_m"]))<1e-9
        assert abs(o3[0]-float(r["NN_ppm"]))<1e-12
        fit=fit_by_uid[uid]
        assert float(r["lambda"])==float(fit["lambda_elegida"])
        scaled=(dz-float(fit["media_delta_z_m"]))/float(fit["desviacion_delta_z_m"]) if float(fit["desviacion_delta_z_m"]) else 0
        assert abs(scaled-float(r["delta_z_escalado"]))<1e-9
        raw=base+float(fit["beta0_ppm"])+float(fit["beta_z_ppm"])*scaled
        assert abs(raw-float(r["Ridge_bruto_ppm"]))<1e-11
        assert abs(max(0,raw)-float(r["Ridge_ppm"]))<1e-11
        assert int(r["truncado"])==int(raw<0)
        assert math.isfinite(float(r["observacion_ppm"]))
        by_sm[(uid,month)].append((float(r["observacion_ppm"]),float(r["NN_ppm"]),float(r["IDW_ppm"]),float(r["Ridge_ppm"]),int(r["truncado"])))
        n+=1;trunc+=int(r["truncado"])
    assert n==sum(v for (cl,*_),v in expected.items() if cl==track)
    for (cl,uid,month),want in expected.items():
        if cl==track:assert len(by_sm[(uid,month)])==want,(track,uid,month,want,len(by_sm[(uid,month)]))

    def metric(rows,model):
        index={"NN":1,"IDW_p2":2,"Ridge":3}[model]
        if not rows:return {"n":0,"MAE_ppm":"","RMSE_ppm":"","sesgo_ppm":"","diferencia_MAE_Ridge_menos_IDW_ppm":"","truncados_Ridge":0}
        err=[r[index]-r[0] for r in rows]
        d=sum(abs(r[3]-r[0])-abs(r[2]-r[0]) for r in rows)/len(rows)
        return {"n":len(rows),"MAE_ppm":sum(abs(x) for x in err)/len(rows),"RMSE_ppm":math.sqrt(sum(x*x for x in err)/len(rows)),"sesgo_ppm":sum(err)/len(rows),
                "diferencia_MAE_Ridge_menos_IDW_ppm":d if model=="Ridge" else "","truncados_Ridge":sum(r[4] for r in rows) if model=="Ridge" else 0}
    bystation=collections.defaultdict(list);bymonth=collections.defaultdict(list);byzone=collections.defaultdict(list);allrows=[]
    sm_rows=[]
    for uid,code_zone in station_info.items():
        code,zone=code_zone
        for month in [f"2023-{m:02d}" for m in range(1,13)]:
            rows=by_sm[(uid,month)]
            bystation[(uid,code,zone)].extend(rows);bymonth[month].extend(rows);byzone[zone].extend(rows);allrows.extend(rows)
            for model in MODELS:
                sm_rows.append({"clase":track,"objetivo_uid":uid,"objetivo":code,"zona":zone,"mes":month,"modelo":model,
                                "referencias_numericas":denoms[(uid,month)],"cobertura_sobre_referencias":len(rows)/denoms[(uid,month)] if denoms[(uid,month)] else "",**metric(rows,model)})
    write(HERE/f"metricas_{track}_estacion_mes.csv",sm_rows)
    def aggregate(groups,kind):
        out=[]
        for key,rows in sorted(groups.items()):
            ids=[(uid,month) for uid,code_zone in station_info.items() for month in [f"2023-{m:02d}" for m in range(1,13)]
                 if (kind=="estacion" and uid==key[0]) or (kind=="mes" and month==key) or (kind=="zona" and code_zone[1]==key)]
            denom=sum(denoms[x] for x in ids)
            head={"objetivo_uid":key[0],"objetivo":key[1],"zona":key[2]} if kind=="estacion" else {kind:key}
            for model in MODELS:
                out.append({"clase":track,**head,"modelo":model,"referencias_numericas":denom,"cobertura_sobre_referencias":len(rows)/denom if denom else "",**metric(rows,model)})
        return out
    sr=aggregate(bystation,"estacion")
    mr=aggregate(bymonth,"mes")
    zr=aggregate(byzone,"zona")
    write(HERE/f"metricas_{track}_estacion.csv",sr)
    write(HERE/f"metricas_{track}_mes.csv",mr)
    write(HERE/f"metricas_{track}_zona.csv",zr)
    micro=[];macro=[]
    station_metrics=collections.defaultdict(dict)
    for r in sr:station_metrics[r["objetivo_uid"]][r["modelo"]]=r
    for model in MODELS:
        micro.append({"clase":track,"agregacion":"por_observaciones","modelo":model,**metric(allrows,model)})
        participating=[x[model] for x in station_metrics.values() if int(x[model]["n"])>0]
        macro.append({"clase":track,"agregacion":"igual_por_estacion_evaluable","modelo":model,"estaciones":len(participating),"n_total":n,
                      "MAE_ppm":sum(float(x["MAE_ppm"]) for x in participating)/len(participating) if participating else "",
                      "RMSE_ppm":sum(float(x["RMSE_ppm"]) for x in participating)/len(participating) if participating else "",
                      "sesgo_ppm":sum(float(x["sesgo_ppm"]) for x in participating)/len(participating) if participating else "",
                      "diferencia_MAE_Ridge_menos_IDW_ppm":sum(float(x["diferencia_MAE_Ridge_menos_IDW_ppm"]) for x in participating)/len(participating) if model=="Ridge" and participating else "",
                      "truncados_Ridge":trunc if model=="Ridge" else 0})
    write(HERE/f"metricas_{track}_micro.csv",micro)
    write(HERE/f"metricas_{track}_macro.csv",macro)
    deterioration=[]
    for uid,models in station_metrics.items():
        idw=models["IDW_p2"];ridge=models["Ridge"]
        deterioration.append({"clase":track,"objetivo_uid":uid,"objetivo":ridge["objetivo"],"zona":ridge["zona"],"n":ridge["n"],
                              "MAE_IDW_ppm":idw["MAE_ppm"],"MAE_Ridge_ppm":ridge["MAE_ppm"],
                              "diferencia_Ridge_menos_IDW_ppm":float(ridge["MAE_ppm"])-float(idw["MAE_ppm"]) if int(ridge["n"]) else "",
                              "deterioro":int(float(ridge["MAE_ppm"])>float(idw["MAE_ppm"])) if int(ridge["n"]) else ""})
    write(HERE/f"deterioros_{track}_estacion.csv",deterioration)
    all_output[track]={"n":n,"estaciones_n_mayor_0":sum(int(x["Ridge"]["n"])>0 for x in station_metrics.values()),"truncados":trunc,
                       "micro":micro,"macro":macro,"deterioros_estacion":sum(x["deterioro"]==1 for x in deterioration)}

prior=list(read(ROOT/"evaluacion_anual_o3_2023_v1/resultados/metricas_anual.csv"))
pr={(x["objetivo_uid"],x["modelo"]):x for x in prior}
for r in read(HERE/"metricas_interior_estacion.csv"):
    if r["modelo"] not in ("NN","IDW_p2"):continue
    p=pr[(r["objetivo_uid"],r["modelo"])]
    assert int(r["n"])==int(p["n"])
    if int(r["n"]):
        for x,y in [("MAE_ppm","MAE_ppm"),("RMSE_ppm","RMSE_ppm"),("sesgo_ppm","sesgo_ppm")]:
            assert abs(float(r[x])-float(p[y]))<2e-12,(r["objetivo"],x,r[x],p[y])

summary={"configuracion_sha256":hashlib.sha256((HERE/"configuracion_ejecucion.json").read_bytes()).hexdigest(),
         "antecedente_v2_sha256":hashlib.sha256((V2/"configuracion_fijada.json").read_bytes()).hexdigest(),
         "particiones_internas":len(inner),"pliegues_externos":len(fits),"resultados":all_output,
         "contraste_NN_IDW_con_evaluacion_anual":True,
         "2023":"evaluacion_espacial_de_desarrollo",
         "exterior":"experimental_separado_sin_app"}
(HERE/"resumen_resultados.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({track:{"n":d["n"],"estaciones":d["estaciones_n_mayor_0"],"truncados":d["truncados"],"deterioros_estacion":d["deterioros_estacion"]} for track,d in all_output.items()},ensure_ascii=False))

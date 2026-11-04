"""Contrasta byte a byte la ejecución principal con la carpeta limpia."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CLEAN=ROOT/"reproduccion_limpia_ridge_desnivel_2023_v2"
names=[
    "preajuste.json","particiones_preajuste_32.csv","sensibilidad_celda_CEM_32.csv",
    "pruebas_donantes.csv","pruebas_kernel.txt","seleccion_interna_992.csv",
    "ajustes_externos_32.csv","predicciones_interiores.csv",
    "predicciones_exteriores_experimentales.csv","resumen_resultados.json",
    "metricas_interior_estacion_mes.csv","metricas_interior_estacion.csv",
    "metricas_interior_mes.csv","metricas_interior_zona.csv",
    "metricas_interior_micro.csv","metricas_interior_macro.csv",
    "deterioros_interior_estacion.csv",
    "metricas_exterior_estacion_mes.csv","metricas_exterior_estacion.csv",
    "metricas_exterior_mes.csv","metricas_exterior_zona.csv",
    "metricas_exterior_micro.csv","metricas_exterior_macro.csv",
    "deterioros_exterior_estacion.csv",
    "figuras/01_interior_diferencia_estacion.png",
    "figuras/02_interior_mae_mes.png",
    "figuras/03_exterior_experimental_mae_zona.png"
]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
out=[]
for name in names:
    a,b=HERE/name,CLEAN/name
    if not a.exists() or not b.exists():raise FileNotFoundError(name)
    h1,h2=sha(a),sha(b)
    if h1!=h2:raise ValueError(f"Reproducción distinta: {name}")
    out.append({"archivo":name,"sha256":h1,"bytes":a.stat().st_size})
for folder in (HERE,CLEAN):
    manifest=json.loads((folder/"MANIFIESTO_PRE_ERRORES.json").read_text(encoding="utf-8"))
    assert len(manifest["archivos"])==57 and manifest["etapa"]=="antes_del_ajuste_y_errores_O3"
result={"reproduccion":"desde_carpeta_limpia_con_codigo_configuracion_e_insumos_verificados",
        "carpeta_limpia":str(CLEAN),"archivos_identicos":len(out),"detalle":out,
        "interior_y_exterior_separados":True}
(HERE/"verificacion_reproduccion_limpia.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"Reproducción limpia: {len(out)} artefactos idénticos por SHA-256")

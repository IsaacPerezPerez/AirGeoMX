"""Guarda hashes de código, configuración e insumos antes de calcular errores."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
V2=ROOT/"viabilidad_ridge_desnivel_2023_v2"
paths=[
    HERE/"configuracion_ejecucion.json",HERE/"preajuste.json",HERE/"CEM3_DescribeCoverage.xml",
    HERE/"preajuste.py",HERE/"preparar_ejecucion.py",HERE/"evaluar_ridge.cpp",
    HERE/"evaluar_ridge.exe",HERE/"test_casos.py",HERE/"resumir_resultados.py",HERE/"figuras.py",
    HERE/"congelar.py",HERE/"ejecutar.py",
    HERE/"estaciones_32.tsv",HERE/"parametros.txt",HERE/"valores_O3_32x8760.bin",
    V2/"PROTOCOLO_V2.md",V2/"configuracion_fijada.json",V2/"elevaciones_CEM3_32.json",
    ROOT/"evaluacion_anual_o3_2023_v1/configuracion_fijada.json",
    V2/"viabilidad_pliegues_externos_32.csv",V2/"viabilidad_particiones_internas_992.csv",
    ROOT/"base_anual_2023/base_o3_2023.csv",
    ROOT/"AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reproducir_geometria.py",
    ROOT/"AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json",
    ROOT/"AirGeoMX_Multisitio_Local_Ejecucion_v1/modelos.py"
]
elev=json.loads((V2/"elevaciones_CEM3_32.json").read_text(encoding="utf-8"))
paths.extend(ROOT/e["archivo"] for e in elev)
assert len(paths)==57 and len(set(paths))==len(paths)
if any((HERE/name).exists() for name in ("predicciones_interiores.csv","predicciones_exteriores_experimentales.csv","resumen_resultados.json")):
    raise RuntimeError("Ya hay resultados de evaluación; no sobrescribir el manifiesto previo")
entries={str(p.relative_to(ROOT)).replace("\\","/"):{"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size} for p in paths}
manifest={"id":"AirGeoMX-Ridge-desnivel-v2-pre-errores","creado_utc":datetime.now(timezone.utc).isoformat(),
          "etapa":"antes_del_ajuste_y_errores_O3","archivos":entries,
          "sin_errores_calculados_en_esta_carpeta":True}
(HERE/"MANIFIESTO_PRE_ERRORES.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"Manifiesto previo: {len(entries)} archivos")

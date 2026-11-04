"""Comprobaciones previas al ajuste: pliegues, CEM y marcos horizontales."""
import csv
import hashlib
import json
import math
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V2 = ROOT / "viabilidad_ridge_desnivel_2023_v2"
cfg = json.loads((V2 / "configuracion_fijada.json").read_text(encoding="utf-8"))
elev = json.loads((V2 / "elevaciones_CEM3_32.json").read_text(encoding="utf-8"))
annual = json.loads((ROOT / "evaluacion_anual_o3_2023_v1/configuracion_fijada.json").read_text(encoding="utf-8"))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

for rel, expected in cfg["fuentes_sha256"].items():
    if sha(ROOT / rel) != expected:
        raise ValueError(f"Fuente modificada: {rel}")
with (V2 / "viabilidad_pliegues_externos_32.csv").open(encoding="utf-8-sig", newline="") as f:
    folds = list(csv.DictReader(f))
assert len(folds) == 32
summary = []
for r in folds:
    viable = int(r["internos_viables_para_seleccion"])
    train = int(r["estaciones_entrenamiento_final_interior"])
    assert viable >= 2 and train >= 2
    summary.append({"externo_uid": r["externo_uid"], "externo": r["externo"], "zona": r["zona"],
                    "externo_interior_elegibles": int(r["externo_interior_elegibles"]),
                    "externo_exterior_experimental": int(r["externo_exterior_experimentales_con_referencia"]),
                    "internos_con_validacion_y_entrenamiento": viable,
                    "estaciones_entrenamiento_final": train,
                    "puede_seleccionar_lambda": 1,
                    "puede_evaluarse_interior": int(r["externo_interior_elegibles"]) > 0})
with (HERE / "particiones_preajuste_32.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0]))
    w.writeheader()
    w.writerows(summary)

description = (HERE / "CEM3_DescribeCoverage.xml").read_text(encoding="utf-8")
assert "cem30_workespace:cem3_r15" in description
assert "CEM30_R15m_WGS84" in description
assert "<wcs:requestResponseCRSs>EPSG:4326</wcs:requestResponseCRSs>" in description
assert len(elev) == 32 and {e["uid"] for e in elev} == {s["uid"] for s in annual["estaciones"]}
neighbors = []
for e in elev:
    p = ROOT / e["archivo"]
    if sha(p) != e["sha256"]:
        raise ValueError(f"Recorte CEM modificado: {p}")
    with Image.open(p) as im:
        assert im.tag_v2[42113] == "-32768.0"
        assert 4326 in im.tag_v2[34735]
        assert im.size == (14,14)
        t = im.tag_v2[34264]
        u = (e["lon"]-t[3])/t[0]
        v = (e["lat"]-t[7])/t[5]
        snap = lambda x: round(x) if abs(x-round(x))<=1e-8 else x
        col,row = math.floor(snap(u)),math.floor(snap(v))
        assert (row,col)==(e["fila_base0"],e["columna_base0"])
        assert im.getpixel((col,row))==e["z_m"] and e["z_m"]!=-32768
        nearby = [im.getpixel((c,r)) for r in (row-1,row) for c in (col-1,col)]
        neighbors.append({"uid":e["uid"],"codigo":e["codigo"],"z_m":e["z_m"],
                          "cuatro_pixeles_min_m":min(nearby),"cuatro_pixeles_max_m":max(nearby),
                          "amplitud_cuatro_pixeles_m":max(nearby)-min(nearby)})
with (HERE / "sensibilidad_celda_CEM_32.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(neighbors[0]))
    w.writeheader();w.writerows(neighbors)

result = {"configuracion_v2_sha256":sha(V2/"configuracion_fijada.json"),
          "DescribeCoverage_sha256":sha(HERE/"CEM3_DescribeCoverage.xml"),
          "servicio_capa":"cem30_workespace:cem3_r15",
          "servicio_etiqueta":"CEM30_R15m_WGS84",
          "servicio_requestResponseCRS":"EPSG:4326",
          "recortes_EPSG4326_y_lectura_correcta":len(neighbors),
          "z_AJM_CEM_m":next(e["z_m"] for e in elev if e["codigo"]=="AJM"),
          "z_AJM_ficha_m":2619,
          "diferencia_AJM_CEM_menos_ficha_m":-22,
          "datum_fichas_estacion":"no_declarado_en_insumos_conservados",
          "marco_horizontal_dictamen":"consulta_EPSG4326_del_servicio_WGS84_tecnicamente_coherente; equivalencia_geodesica_e_historica_de_fichas_no_certificada",
          "incompatibilidad_material_demostrada":False,
          "pliegues_externos_pueden_seleccionar_lambda":sum(r["puede_seleccionar_lambda"] for r in summary),
          "pliegues_externos_con_evaluacion_interior":sum(r["puede_evaluarse_interior"] for r in summary),
          "internos_viables_total":sum(r["internos_con_validacion_y_entrenamiento"] for r in summary),
          "amplitud_cuatro_pixeles_max_m":max(r["amplitud_cuatro_pixeles_m"] for r in neighbors),
          "sin_errores_ni_ajuste":True}
(HERE/"preajuste.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))

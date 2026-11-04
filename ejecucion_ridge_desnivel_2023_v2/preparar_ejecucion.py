"""Prepara valores O3 locales para el ejecutor, sin calcular predicciones o errores."""
from array import array
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V2 = ROOT / "viabilidad_ridge_desnivel_2023_v2"
cfg = json.loads((V2 / "configuracion_fijada.json").read_text(encoding="utf-8"))
annual = json.loads((ROOT / "evaluacion_anual_o3_2023_v1/configuracion_fijada.json").read_text(encoding="utf-8"))
elev = json.loads((V2 / "elevaciones_CEM3_32.json").read_text(encoding="utf-8"))
assert sys.byteorder == "little"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for rel, expected in cfg["fuentes_sha256"].items():
    if sha(ROOT / rel) != expected:
        raise ValueError(f"Insumo cambiado: {rel}")
assert sha(V2 / "configuracion_fijada.json") == json.loads((HERE / "preajuste.json").read_text(encoding="utf-8"))["configuracion_v2_sha256"]
assert len(elev) == len(annual["estaciones"]) == 32
by_elev = {e["uid"]: e for e in elev}
for s in annual["estaciones"]:
    e = by_elev[s["uid"]]
    assert s["codigo"] == e["codigo"] and math.isfinite(e["z_m"]) and e["z_m"] != -32768
    assert sha(ROOT / e["archivo"]) == e["sha256"]
values = array("d", [math.nan]) * (8760 * 32)
seen = bytearray(8760 * 32)
uid_j = {s["uid"]: j for j,s in enumerate(annual["estaciones"])}
with (ROOT / "base_anual_2023/base_o3_2023.csv").open(encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        j = uid_j.get(r["estacion_uid"])
        if j is None:
            continue
        h = (date.fromisoformat(r["fecha_publicada"]) - date(2023,1,1)).days*24 + int(r["hora_publicada"])
        if not 0 <= h < 8760 or seen[h*32+j]:
            raise ValueError("Etiqueta O3 duplicada o fuera de periodo")
        assert r["codigo"] == annual["estaciones"][j]["codigo"]
        seen[h*32+j] = 1
        if r["concentracion_ppm"]:
            v = float(r["concentracion_ppm"])
            if not math.isfinite(v) or v < 0:
                raise ValueError("Valor O3 negativo/no finito")
            values[h*32+j] = v
assert all(seen) and sum(math.isfinite(v) for v in values) == 212041
with (HERE / "valores_O3_32x8760.bin").open("wb") as f:
    values.tofile(f)

with (V2 / "estaciones_32.tsv").open(encoding="utf-8", newline="") as src, (HERE / "estaciones_32.tsv").open("w", encoding="utf-8", newline="") as dst:
    dst.write(src.read())
with (HERE / "parametros.txt").open("w", encoding="utf-8") as f:
    assert cfg["soporte"]["k"] == 5 and cfg["soporte"]["p"] == 2
    assert cfg["modelo_futuro"]["lambda_candidatos"] == [0.01,0.1,1.0]
    f.write("0.01 0.1 1.0\n")
print("Matriz O3 verificada: 32 x 8760, 212041 valores numéricos")

"""Contraste independiente de casos pequeños con geometría y pesos originales."""
from array import array
import csv
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OLD=ROOT/"AirGeoMX_Multisitio_Local_Ejecucion_v1"
sys.path.insert(0,str(OLD))
from protocolo import reproducir_geometria as geo
from modelos import pesos_idw

rules=json.loads((OLD/"protocolo/reglas_comparacion_v1.json").read_text(encoding="utf-8"))
with (HERE/"estaciones_32.tsv").open(encoding="utf-8",newline="") as f:
    stations=list(csv.DictReader(f,delimiter="\t"))
with (HERE/"pruebas_donantes.csv").open(encoding="utf-8",newline="") as f:
    cases=list(csv.DictReader(f))
values=array("d")
with (HERE/"valores_O3_32x8760.bin").open("rb") as f:values.fromfile(f,8760*32)
assert len(cases)==3 and len(values)==8760*32
code_j={s["codigo"]:i for i,s in enumerate(stations)}
xy={s["codigo"]:(float(s["x_m"]),float(s["y_m"])) for s in stations}

for case in cases:
    target=case["objetivo"]
    h=int(case["hora_indice"])
    excluded={int(x) for x in case["excluidos_indice"].split(";")}
    available=[s["codigo"] for j,s in enumerate(stations) if j not in excluded and math.isfinite(values[h*32+j])]
    _,selected,state,_,_,_=geo.select_case(target,available,xy,5,rules)
    actual=[code_j[c] for _,c in selected]
    expected=[int(x) for x in case["donantes_indice"].split(";")]
    assert actual==expected and len(actual)==5 and not excluded.intersection(actual)
    weights=pesos_idw(selected,2,rules["distancia_cero_m"])
    actual_weights=[weights[c] for _,c in selected]
    stored_weights=[float(x) for x in case["pesos_IDW"].split(";")]
    assert all(abs(a-b)<1e-12 for a,b in zip(actual_weights,stored_weights))
    dz=float(stations[code_j[target]]["z_m"])-math.fsum(weights[c]*float(stations[code_j[c]]["z_m"]) for _,c in selected)
    assert abs(dz-float(case["delta_z_m"]))<1e-9
    assert state==case["clase"]
assert cases[0]["donantes_indice"]!=cases[1]["donantes_indice"]
assert math.isnan(values[code_j["CHO"]])  # hora 0 del 01-01-2023
toy=(HERE/"pruebas_kernel.txt").read_text(encoding="utf-8")
assert "intercepto=4" in toy and "Truncamiento negativo: 1" in toy and "Empate lambda: 1" in toy
print("Casos pequeños: exclusiones, cambio de donante, pesos, delta_z, escalado, lambda, faltante y truncamiento OK")

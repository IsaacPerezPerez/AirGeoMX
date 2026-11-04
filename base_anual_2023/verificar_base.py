"""Comprobaciones independientes de integridad y conservación de la base anual."""

import calendar
import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import datetime as dt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def stream_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def read_json(path):
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


def verify(data_dir=HERE):
    data_dir = Path(data_dir).resolve()
    manifest = json.loads((data_dir / "manifiesto_adquisicion.json").read_text(encoding="utf-8"))
    blocks = manifest["bloques"]
    assert len(blocks) == 66 and len({b["estacion_uid"] for b in blocks}) == 66
    assert all(b["estado"] == "recuperado_con_numeros" for b in blocks)
    by_uid = {b["estacion_uid"]: b for b in blocks}
    package = ROOT / "AirGeoMX_Viabilidad_Anual_2023_v1"
    plan = {b["id_bloque"]: b for b in read_json(package / "plan_bloques_2023.json")["bloques"]}
    prior = {(b["estacion_id"], b["fuente"]): b["sha256"]
             for b in read_json(package / "insumos/procedencia_anuales.json")}
    bundle_hashes = read_json(package / "SHA256.json")
    sidecars = 0
    unit_contexts = 0
    missing_dates = []
    for block in blocks:
        raw = (package / block["archivo"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == block["sha256"], block["id_bloque"]
        assert block["unidad"] in ("ppm", "ppb")
        assert block["aprobacion_como_donante"] == "pendiente_metodologica"
        if not block["fecha_recuperacion_utc"]:
            missing_dates.append(block["id_bloque"])
        source = plan[block["id_bloque"]]
        if source["estado"] == "reutilizar_original_recuperado":
            assert prior[block["id_sinaica"], block["fuente"]] == block["sha256"]
            assert bundle_hashes[block["archivo"]] == block["sha256"]
        else:
            path = package / block["archivo"]
            log = read_json(path.with_suffix(path.suffix + ".procedencia.json"))
            assert log["sha256"] == block["sha256"]
            assert log["id_bloque"] == block["id_bloque"]
            assert log["parametros"]["datosBusq[estaciones][0]"] == str(block["id_sinaica"])
            assert log["parametros"]["datosBusq[yIni]"] == log["parametros"]["datosBusq[yFin]"] == "2023"
            assert log["parametros"]["datosBusq[paramId]"] == "O3"
            assert log["http"] == 200
            assert log["unidad_declarada"] == block["unidad"]
            unit_raw = (package / log["unidad_contexto_archivo"]).read_bytes()
            if log.get("unidad_contexto_sha256"):
                assert hashlib.sha256(unit_raw).hexdigest() == log["unidad_contexto_sha256"]
            match = re.search(r'case\s+["\x27]O3["\x27]\s*:(?:(?!return)[\s\S])*?return\s+["\x27]([^"\x27]+)', unit_raw.decode("utf-8"))
            assert match and match[1] == block["unidad"]
            sidecars += 1
            unit_contexts += 1
    counts = collections.defaultdict(lambda: collections.Counter())
    seen = set()
    total = 0
    for row in stream_rows(data_dir / "base_o3_2023.csv"):
        uid = row["estacion_uid"]
        block = by_uid[uid]
        key = (uid, row["fecha_publicada"], int(row["hora_publicada"]))
        assert key not in seen, key
        seen.add(key)
        assert row["fecha_publicada"].startswith("2023-") and 0 <= key[2] <= 23
        assert int(row["id_sinaica"]) == block["id_sinaica"]
        assert int(row["red_id"]) == block["red_id"]
        assert row["archivo_fuente"].endswith(block["archivo"])
        assert row["sha256_fuente"] == block["sha256"]
        assert row["unidad_original"] == block["unidad"]
        factor = 1.0 if row["unidad_original"] == "ppm" else .001
        assert float(row["factor_a_ppm"]) == factor
        raw = json.loads(row["fila_original_json"])
        source_field = "valor" if block["fuente"] == "SINAICA_V" else str(block["id_sinaica"])
        value = raw[source_field]
        assert row["fecha_publicada"] == raw["fecha"] and key[2] == raw["hora"]
        assert row["parametro_original"] == raw.get("parametro", "O3")
        counter = counts[uid, row["fecha_publicada"][:7]]
        counter["filas"] += 1
        if value is None:
            assert row["concentracion_original"] == row["concentracion_ppm"] == ""
            counter["nulos"] += 1
        else:
            assert math.isfinite(value)
            assert float(row["concentracion_original"]) == value
            assert math.isclose(float(row["concentracion_ppm"]), value*factor, rel_tol=0, abs_tol=1e-15)
            counter["numericos"] += 1
            counter["ceros"] += value == 0
        total += 1
    assert total == 66*8760 == manifest["totales"]["filas"]
    monthly = rows(data_dir / "disponibilidad_mensual.csv")
    assert len(monthly) == 66*12
    for row in monthly:
        count = counts[row["estacion_uid"], row["mes"]]
        expected = calendar.monthrange(2023, int(row["mes"][-2:]))[1]*24
        assert int(row["esperados"]) == expected
        for field, counter_key in (("filas", "filas"), ("numericos", "numericos"),
                                   ("nulos_publicados", "nulos"), ("ceros", "ceros")):
            assert int(row[field]) == count[counter_key], (row["id_bloque"], row["mes"], field)
        assert int(row["etiquetas_ausentes"]) == expected-count["filas"]
    gaps = rows(data_dir / "huecos.csv")
    periods = rows(data_dir / "periodos_con_numeros.csv")
    assert sum(int(r["horas"]) for r in periods) == manifest["totales"]["numericos"]
    assert sum(int(r["horas"]) for r in gaps if r["tipo"] == "nulo_publicado") == manifest["totales"]["nulos"]
    assert not rows(data_dir / "bloques_pendientes.csv")
    assert not rows(data_dir / "conflictos_y_cuarentena.csv")
    assert any(b["codigo"] == "ATI" and b["id_sinaica"] == 82 for b in blocks)
    assert any(b["codigo"] == "ATI" and b["id_sinaica"] == 243 for b in blocks)
    result = {"bloques": len(blocks), "filas": total, "numericos": manifest["totales"]["numericos"],
              "nulos": manifest["totales"]["nulos"], "ceros": manifest["totales"]["ceros"],
              "meses": len(monthly), "periodos_con_numeros": len(periods), "huecos": len(gaps),
              "duplicados": 0, "conflictos": 0, "pendientes_descarga": 0,
              "originales_reutilizados_con_hash_previo": sum(plan[b["id_bloque"]]["estado"] == "reutilizar_original_recuperado" for b in blocks),
              "originales_nuevos_con_sidecar_y_unidad": sidecars,
              "contextos_unidad_verificados": unit_contexts,
              "fecha_recuperacion_no_documentada": missing_dates,
              "fecha_verificacion_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
    (data_dir / "verificacion_final.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directorio", type=Path, default=HERE)
    args = parser.parse_args()
    verify(args.directorio)

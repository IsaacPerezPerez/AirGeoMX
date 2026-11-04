"""Construye la base anual 2023 desde originales verificados, sin acceder a la red."""

import calendar
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "AirGeoMX_Viabilidad_Anual_2023_v1"
sys.path.insert(0, str(PACKAGE))
from validar_anual import normalizar, parse_original


def read_json(path, default=None):
    if not path.exists():
        return default
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic_json(path, value):
    tmp = path.with_suffix(path.suffix + ".partial")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_csv(folder, name, rows, fields):
    path = folder / name
    tmp = path.with_suffix(path.suffix + ".partial")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def raw_rows(raw, block):
    text = raw.decode("utf-8-sig")
    if block["fuente"] == "SINAICA_V":
        match = re.search(r"var dat = (\[.*?\]);", text, re.S)
        if not match:
            raise ValueError("Arreglo SINAICA no encontrado")
        return json.loads(match[1])
    return json.loads(text)


def label_grid():
    start = dt.datetime(2023, 1, 1)
    return [(start + dt.timedelta(hours=i)).strftime("%Y-%m-%d %H:%M") for i in range(8760)]


def period_runs(block, states, kind):
    current = None
    begin = None
    count = 0
    for i, status in enumerate(states + [None]):
        if status == current:
            count += 1
            continue
        if current == kind:
            yield {"id_bloque": block["id_bloque"], "estacion_uid": f"SINAICA:{block['red_id']}:{block['id_sinaica']}",
                   "codigo": block["codigo"], "tipo": current, "inicio_etiqueta": begin,
                   "fin_etiqueta": GRID[i-1], "horas": count}
        current = status
        begin = GRID[i] if i < len(GRID) else None
        count = 1


GRID = label_grid()
BASE_FIELDS = ["estacion_uid", "id_sinaica", "codigo", "red_id", "red", "smca", "fuente",
               "fecha_publicada", "hora_publicada", "concentracion_original", "unidad_original",
               "factor_a_ppm", "concentracion_ppm", "id_registro_original", "bandO_original",
               "val_original", "numEstaciones_original", "parametro_original", "fila_original_json",
               "archivo_fuente", "sha256_fuente", "contexto_unidad", "zona_horaria_verificada"]
MONTH_FIELDS = ["id_bloque", "estacion_uid", "codigo", "red_id", "mes", "estado_bloque", "esperados",
                "filas", "numericos", "nulos_publicados", "etiquetas_ausentes", "ceros", "negativos",
                "duplicados", "disponibilidad_pct"]
PERIOD_FIELDS = ["id_bloque", "estacion_uid", "codigo", "tipo", "inicio_etiqueta", "fin_etiqueta", "horas"]


def build(out_dir=HERE, overwrite=False):
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if (out_dir / "base_o3_2023.csv").exists() and not overwrite:
        raise ValueError("La salida ya existe; use --salida con una carpeta nueva para conservarla")
    plan = read_json(PACKAGE / "plan_bloques_2023.json")
    prior = {(x["estacion_id"], x["fuente"]): x for x in read_json(PACKAGE / "insumos/procedencia_anuales.json", [])}
    state = read_json(HERE / "estado_adquisicion.json", {"bloques": {}})
    with (PACKAGE / "resultados/AirGeoMX_Inventario_Anual_2023.csv").open(encoding="utf-8-sig", newline="") as f:
        inventory = {int(r["id_sinaica"]): r for r in csv.DictReader(f)}
    manifest, monthly, gaps, periods, pending, conflicts, methodological = [], [], [], [], [], [], []
    totals = {"estaciones": 0, "filas": 0, "numericos": 0, "nulos": 0, "ceros": 0}
    output = out_dir / "base_o3_2023.csv"
    partial = output.with_suffix(".csv.partial")
    with partial.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BASE_FIELDS)
        writer.writeheader()
        for block in plan["bloques"]:
            sid = block["id_sinaica"]
            path = PACKAGE / block["archivo"]
            status = state.get("bloques", {}).get(block["id_bloque"], {})
            source = prior.get((sid, block["fuente"]))
            entry = {"id_bloque": block["id_bloque"], "estacion_uid": f"SINAICA:{block['red_id']}:{sid}",
                     "id_sinaica": sid, "codigo": block["codigo"], "red_id": block["red_id"],
                     "smca": block["smca"], "fuente": block["fuente"], "archivo": block["archivo"],
                     "estado": "pendiente_descarga", "sha256": None, "fecha_recuperacion_utc": None,
                     "unidad": None, "contexto_unidad": None, "filas": 0, "numericos": 0, "nulos": 0,
                     "etiquetas_ausentes": 8760, "reserva_espacial": block["reserva_espacial"],
                     "aprobacion_como_donante": "pendiente_metodologica",
                     "pendientes_metodologicos": ["coordenadas_y_vigencia_2023", "reloj_comun_e_intervalo_horario",
                                                   "calidad_por_observacion", "representatividad_entre_valles"]}
            rows = []
            block_output = []
            checks = None
            raw = None
            try:
                if not path.is_file():
                    entry["estado"] = status.get("estado", "pendiente_descarga")
                    entry["detalle"] = status.get("error", "Original anual no incluido")
                else:
                    raw = path.read_bytes()
                    digest = sha(raw)
                    log = read_json(path.with_suffix(path.suffix + ".procedencia.json"), {})
                    oldlog = read_json(path.with_suffix(".log.json"), {}) or read_json(path.with_suffix(path.suffix + ".log.json"), {})
                    expected = source["sha256"] if source else log.get("sha256")
                    if expected and digest != expected:
                        raise ValueError("SHA-256 distinto del original documentado")
                    if block["estado"] == "pendiente" and (not log.get("unidad_declarada") or not log.get("unidad_contexto_archivo")):
                        raise ValueError("Unidad o procedencia de descarga no verificadas")
                    unit = block["unidad"] if block["estado"] != "pendiente" else log["unidad_declarada"]
                    if unit not in ("ppm", "ppb"):
                        raise ValueError("Unidad sin documentar")
                    context = (log.get("unidad_contexto_archivo") if log else None) or (
                        "originales_reutilizados/antecedente_valid.js + plan_bloques_2023.json")
                    if log.get("unidad_contexto_archivo"):
                        unit_file = PACKAGE / log["unidad_contexto_archivo"]
                        if not unit_file.is_file():
                            raise ValueError("Falta el contexto de unidad de la descarga")
                        unit_raw = unit_file.read_bytes()
                        if log.get("unidad_contexto_sha256") and sha(unit_raw) != log["unidad_contexto_sha256"]:
                            raise ValueError("SHA-256 del contexto de unidad distinto")
                        match = re.search(r'case\s+["\x27]O3["\x27]\s*:(?:(?!return)[\s\S])*?return\s+["\x27]([^"\x27]+)', unit_raw.decode("utf-8"))
                        if not match or match[1] != unit:
                            raise ValueError("Unidad O3 distinta del contexto guardado")
                    rows, checks = parse_original(raw, sid, block["fuente"])
                    normalized = normalizar(rows, unit)
                    originals = raw_rows(raw, block)
                    if len(originals) != len(rows):
                        raise ValueError("Conteo original/normalizado diferente")
                    if any(m["negativos"] for m in checks["mensual"]):
                        raise ValueError("Valor negativo; revisar sin recortar")
                    seen = set()
                    for original, row in zip(originals, normalized):
                        key = (entry["estacion_uid"], row["fecha_publicada"], row["hora_publicada"])
                        if key in seen:
                            raise ValueError("Etiqueta duplicada")
                        seen.add(key)
                        block_output.append({"estacion_uid": entry["estacion_uid"], "id_sinaica": sid,
                            "codigo": block["codigo"], "red_id": block["red_id"], "red": inventory[sid]["red"],
                            "smca": block["smca"], "fuente": block["fuente"],
                            "fecha_publicada": row["fecha_publicada"], "hora_publicada": row["hora_publicada"],
                            "concentracion_original": row["concentracion_original"], "unidad_original": unit,
                            "factor_a_ppm": row["factor_a_ppm"], "concentracion_ppm": row["concentracion_ppm"],
                            "id_registro_original": original.get("id"), "bandO_original": original.get("bandO"),
                            "val_original": original.get("val"), "numEstaciones_original": original.get("numEstaciones"),
                            "parametro_original": original.get("parametro", "O3"),
                            "fila_original_json": json.dumps(original, ensure_ascii=False, separators=(",", ":")),
                            "archivo_fuente": str(path.relative_to(HERE.parent)).replace("\\", "/"),
                            "sha256_fuente": digest, "contexto_unidad": context,
                            "zona_horaria_verificada": ""})
                    numeric = sum(m["numericos"] for m in checks["mensual"])
                    entry.update(estado="recuperado_con_numeros" if numeric else "recuperado_sin_numeros",
                                 sha256=digest, fecha_recuperacion_utc=log.get("fecha_recuperacion_utc") or log.get("fecha_consulta_utc")
                                    or oldlog.get("fin_utc") or oldlog.get("fecha_utc"),
                                 unidad=unit, contexto_unidad=context, filas=len(rows), numericos=numeric,
                                 nulos=len(rows)-numeric, etiquetas_ausentes=checks["etiquetas_ausentes"])
                    writer.writerows(block_output)
                    totals["estaciones"] += 1
                    totals["filas"] += len(rows)
                    totals["numericos"] += numeric
                    totals["nulos"] += len(rows)-numeric
                    totals["ceros"] += sum(m["ceros"] for m in checks["mensual"])
            except Exception as exc:
                entry.update(estado="cuarentena", detalle=f"{type(exc).__name__}: {exc}", sha256=sha(raw) if raw else None)
                conflicts.append({"id_bloque": block["id_bloque"], "archivo": block["archivo"], "motivo": entry["detalle"]})
                rows = []
                checks = None
            manifest.append(entry)
            methodological.append({"id_bloque": block["id_bloque"], "estacion_uid": entry["estacion_uid"],
                                   "codigo": block["codigo"], "estado_serie": entry["estado"],
                                   "uso_provisional_descriptivo": "sí" if entry["estado"] == "recuperado_con_numeros" else "no",
                                   "aprobacion_como_donante": "pendiente", "reserva_espacial": block["reserva_espacial"],
                                   "pendientes": ";".join(entry["pendientes_metodologicos"])})
            if entry["estado"] not in ("recuperado_con_numeros", "recuperado_sin_numeros"):
                pending.append({"id_bloque": block["id_bloque"], "codigo": block["codigo"], "estacion_uid": entry["estacion_uid"],
                                "estado": entry["estado"], "archivo": entry["archivo"], "detalle": entry.get("detalle", "")})
            by_label = {f"{r['fecha_publicada']} {r['hora_publicada']:02}:00": r["concentracion_original"] for r in rows}
            if entry["estado"] not in ("recuperado_con_numeros", "recuperado_sin_numeros"):
                states = ["bloque_no_normalizado"] * len(GRID)
            else:
                states = ["etiqueta_ausente" if label not in by_label
                          else "nulo_publicado" if by_label[label] is None else "numero" for label in GRID]
            for month in range(1, 13):
                m = f"2023-{month:02}"
                summary = next((x for x in checks["mensual"] if x["mes"] == m), None) if checks else None
                expected = calendar.monthrange(2023, month)[1]*24
                summary = summary or {"filas": 0, "numericos": 0, "nulos": 0, "ausentes": expected,
                                      "ceros": 0, "negativos": 0, "duplicados": 0}
                monthly.append({"id_bloque": block["id_bloque"], "estacion_uid": entry["estacion_uid"],
                    "codigo": block["codigo"], "red_id": block["red_id"], "mes": m, "estado_bloque": entry["estado"],
                    "esperados": expected, "filas": summary["filas"], "numericos": summary["numericos"],
                    "nulos_publicados": summary["nulos"], "etiquetas_ausentes": summary["ausentes"],
                    "ceros": summary["ceros"], "negativos": summary["negativos"],
                    "duplicados": summary["duplicados"], "disponibilidad_pct": summary["numericos"]/expected*100})
            for kind in ("nulo_publicado", "etiqueta_ausente", "bloque_no_normalizado"):
                gaps.extend(period_runs(block, states, kind))
            periods.extend(period_runs(block, states, "numero"))
            print(block["codigo"], sid, entry["estado"], entry["numericos"], flush=True)
    os.replace(partial, output)
    atomic_json(out_dir / "manifiesto_adquisicion.json", {"fecha_generacion_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "plan": "AirGeoMX_Viabilidad_Anual_2023_v1/plan_bloques_2023.json", "totales": totals,
        "bloques": manifest, "puente_MER_no_duplicado": "SCICA_MER_O3_2023_muestra.json conservado sólo como contraste; tabla usa SINAICA_V"})
    write_csv(out_dir, "disponibilidad_mensual.csv", monthly, MONTH_FIELDS)
    write_csv(out_dir, "huecos.csv", gaps, PERIOD_FIELDS)
    write_csv(out_dir, "periodos_con_numeros.csv", periods, PERIOD_FIELDS)
    write_csv(out_dir, "bloques_pendientes.csv", pending, ["id_bloque", "codigo", "estacion_uid", "estado", "archivo", "detalle"])
    write_csv(out_dir, "conflictos_y_cuarentena.csv", conflicts, ["id_bloque", "archivo", "motivo"])
    write_csv(out_dir, "revisiones_metodologicas.csv", methodological,
              ["id_bloque", "estacion_uid", "codigo", "estado_serie", "uso_provisional_descriptivo",
               "aprobacion_como_donante", "reserva_espacial", "pendientes"])
    print(json.dumps({"totales": totals, "pendientes": len(pending), "conflictos": len(conflicts)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=HERE, help="Carpeta nueva para la reproducción")
    args = parser.parse_args()
    build(args.salida)

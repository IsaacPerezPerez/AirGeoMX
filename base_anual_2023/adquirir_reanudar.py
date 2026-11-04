"""Reanuda únicamente bloques anuales faltantes del plan SCICA; conserva cada original."""

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "AirGeoMX_Viabilidad_Anual_2023_v1"
sys.path.insert(0, str(PACKAGE))
from validar_anual import parse_original  # código conservado del paquete

PLAN = PACKAGE / "plan_bloques_2023.json"
OUT = PACKAGE / "adquisicion"
STATE = HERE / "estado_adquisicion.json"
UNIT_URL = "https://sinaica.inecc.gob.mx/lib/libd/valid.js"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default):
    if not path.exists():
        return default
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        # El ejecutor previo escribió algunos acentos con la página de códigos Windows.
        return json.loads(raw.decode("cp1252"))


def request(url, params=None, timeout=60):
    body = urllib.parse.urlencode(params).encode("utf-8") if params else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "AirGeoMX-2023-academic/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = response.read(5_000_001)
        if len(data) > 5_000_000:
            raise ValueError("Respuesta mayor de 5 MB")
        return data, response.status, {k: v for k, v in response.headers.items() if k.lower() != "set-cookie"}


def unit_context():
    raw, status, headers = request(UNIT_URL, timeout=30)
    match = re.search(r'case\s+["\x27]O3["\x27]\s*:(?:(?!return)[\s\S])*?return\s+["\x27]([^"\x27]+)', raw.decode("utf-8"))
    if not match or match[1] not in {"ppm", "ppb"}:
        raise ValueError("La unidad O3 del código SCICA no está documentada como ppm/ppb")
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = OUT / f"unidad_SCICA_{stamp}.js"
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("Colisión de nombre de contexto de unidad")
    if not path.exists():
        path.write_bytes(raw)
    return {"unidad": match[1], "archivo": str(path.relative_to(PACKAGE)).replace("\\", "/"),
            "sha256": sha(raw), "fecha_recuperacion_utc": now(), "url": UNIT_URL,
            "http": status, "headers": headers}


def check(raw, block):
    rows, checks = parse_original(raw, block["id_sinaica"], block["fuente"])
    if checks["etiquetas_ausentes"] < 0 or any(m["negativos"] for m in checks["mensual"]):
        raise ValueError("Etiquetas o valores negativos: revisar original")
    return rows, checks


def existing(block, state):
    path = PACKAGE / block["archivo"]
    if not path.is_file():
        return None
    raw = path.read_bytes()
    log_path = path.with_suffix(path.suffix + ".procedencia.json")
    prior = read_json(log_path, {})
    if block["estado"] == "pendiente" and (not prior.get("unidad_declarada") or not prior.get("unidad_contexto_archivo")):
        raise ValueError("Original local sin procedencia/unidad; conservar y revisar")
    if prior.get("sha256") and prior["sha256"] != sha(raw):
        raise ValueError("SHA-256 del original local distinto de su procedencia")
    _, checks = check(raw, block)
    return {"estado": "recuperado_con_numeros" if sum(m["numericos"] for m in checks["mensual"]) else "recuperado_sin_numeros",
            "archivo": block["archivo"], "sha256": sha(raw), "unidad": prior.get("unidad_declarada", block["unidad"]),
            "filas": checks["filas"], "numericos": sum(m["numericos"] for m in checks["mensual"]),
            "nulos": sum(m["nulos"] for m in checks["mensual"]), "etiquetas_ausentes": checks["etiquetas_ausentes"],
            "intentos_red": state.get("intentos_red", 0), "fecha_verificacion_utc": now()}


def acquire(block, context, state, pause):
    path = PACKAGE / block["archivo"]
    if path.exists():
        return existing(block, state)
    if block["estado"] != "pendiente":
        return {"estado": "original_citado_no_incluido", "archivo": block["archivo"], "intentos_red": 0}
    attempts = state.get("intentos_red", 0)
    last = None
    while attempts < 2:
        attempts += 1
        try:
            raw, status, headers = request(block["consulta_url"], block["parametros"])
            _, checks = check(raw, block)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                raise ValueError("El original apareció durante la descarga; no sobrescribir")
            partial = path.with_suffix(path.suffix + ".partial")
            partial.write_bytes(raw)
            os.replace(partial, path)
            log = {"id_bloque": block["id_bloque"], "estacion_id": block["id_sinaica"], "codigo": block["codigo"],
                   "red_id": block["red_id"], "fuente": block["fuente"], "anio": 2023,
                   "url": block["consulta_url"], "parametros": block["parametros"],
                   "fecha_recuperacion_utc": now(), "http": status, "headers": headers,
                   "bytes": len(raw), "sha256": sha(raw), "unidad_declarada": context["unidad"],
                   "unidad_contexto_archivo": context["archivo"], "unidad_contexto_sha256": context["sha256"],
                   "zona_horaria_verificada": None, "calidad_instrumental_individual": "pendiente"}
            save_json(path.with_suffix(path.suffix + ".procedencia.json"), log)
            save_json(path.with_suffix(path.suffix + ".validacion.json"), checks)
            return {"estado": "recuperado_con_numeros" if sum(m["numericos"] for m in checks["mensual"]) else "recuperado_sin_numeros",
                    "archivo": block["archivo"], "sha256": sha(raw), "unidad": context["unidad"],
                    "filas": checks["filas"], "numericos": sum(m["numericos"] for m in checks["mensual"]),
                    "nulos": sum(m["nulos"] for m in checks["mensual"]), "etiquetas_ausentes": checks["etiquetas_ausentes"],
                    "intentos_red": attempts, "fecha_recuperacion_utc": log["fecha_recuperacion_utc"]}
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
            if "raw" in locals() and isinstance(raw, bytes) and raw:
                quarantine = OUT / "cuarentena" / f"{block['id_bloque']}_intento_{attempts}_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.bin"
                quarantine.parent.mkdir(parents=True, exist_ok=True)
                quarantine.write_bytes(raw)
                save_json(quarantine.with_suffix(".json"), {"error": last, "sha256": sha(raw), "bytes": len(raw), "fecha_utc": now()})
            if attempts < 2:
                time.sleep(max(pause, 2))
        finally:
            raw = None
    return {"estado": "fallo_descarga_o_validacion", "archivo": block["archivo"],
            "intentos_red": attempts, "error": last, "fecha_ultimo_intento_utc": now()}


def run(block_ids=None, execute=False, pause=1.5):
    plan = read_json(PLAN, {})
    blocks = plan["bloques"]
    selected = [b for b in blocks if block_ids is None or b["id_bloque"] in block_ids]
    if block_ids is not None and set(block_ids) != {b["id_bloque"] for b in selected}:
        raise ValueError("Bloque desconocido")
    if not execute:
        for b in selected:
            print(b["id_bloque"], b["codigo"], "local" if (PACKAGE / b["archivo"]).exists() else "faltante")
        return
    state = read_json(STATE, {"id": "AirGeoMX-Base-Anual-2023", "bloques": {}})
    state["ultima_actualizacion_utc"] = now()
    needs_network = any(b["estado"] == "pendiente" and not (PACKAGE / b["archivo"]).exists()
                        and state["bloques"].get(b["id_bloque"], {}).get("intentos_red", 0) < 2 for b in selected)
    context = unit_context() if needs_network else None
    if context:
        state["contexto_unidad_actual"] = context
        save_json(STATE, state)
    for b in selected:
        old = state["bloques"].get(b["id_bloque"], {})
        try:
            result = acquire(b, context, old, pause)
        except Exception as exc:
            result = {"estado": "cuarentena_local", "archivo": b["archivo"], "error": f"{type(exc).__name__}: {exc}",
                      "intentos_red": old.get("intentos_red", 0)}
        state["bloques"][b["id_bloque"]] = result
        state["ultima_actualizacion_utc"] = now()
        save_json(STATE, state)
        print(b["id_bloque"], b["codigo"], result["estado"], result.get("numericos", ""), flush=True)
        if b["estado"] == "pendiente" and not old and result["estado"].startswith("recuperado"):
            time.sleep(pause)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bloques", nargs="*")
    p.add_argument("--ejecutar", action="store_true")
    p.add_argument("--pausa", type=float, default=1.5)
    args = p.parse_args()
    run(args.bloques, args.ejecutar, args.pausa)

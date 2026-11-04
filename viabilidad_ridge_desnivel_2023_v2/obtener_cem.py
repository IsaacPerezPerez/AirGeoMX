"""Comprueba y, si falta, obtiene recortes CEM 3.0 pequeños para las 32 estaciones."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
cfg = json.loads((HERE / "configuracion_fijada.json").read_text(encoding="utf-8"))
annual = json.loads((ROOT / "evaluacion_anual_o3_2023_v1/configuracion_fijada.json").read_text(encoding="utf-8"))
source = ROOT / "AirGeoMX_Viabilidad_TMP_2023_v1/insumos_v1/evidencia/cem3_consulta_interior.tif"
OUT = HERE / "cem3_recortes"
OUT.mkdir(exist_ok=True)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def extract(path, lon, lat):
    with Image.open(path) as im:
        transform = im.tag_v2.get(34264)
        if not transform or len(transform) != 16 or transform[1] != 0 or transform[4] != 0 or transform[0] <= 0 or transform[5] >= 0:
            raise ValueError("Transformación GeoTIFF inesperada")
        geokey = im.tag_v2.get(34735)
        if not geokey or 4326 not in geokey:
            raise ValueError("EPSG:4326 no comprobado")
        nodata = float(im.tag_v2.get(42113, "nan"))
        if nodata != cfg["CEM"]["NoData"]:
            raise ValueError(f"NoData inesperado: {nodata}")
        colf = (lon - transform[3]) / transform[0]
        rowf = (lat - transform[7]) / transform[5]
        def snap(x):
            return round(x) if abs(x - round(x)) <= 1e-8 else x
        col, row = math.floor(snap(colf)), math.floor(snap(rowf))
        if not 0 <= col < im.width or not 0 <= row < im.height:
            return None
        value = im.getpixel((col, row))
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value == nodata:
            raise ValueError(f"NoData o no finito en {path.name}: {row},{col}")
        return {"z_m": value, "fila_base0": row, "columna_base0": col, "fila_continua": rowf,
                "columna_continua": colf, "NoData": nodata, "tamano": [im.width, im.height],
                "transformacion": list(transform), "EPSG": 4326}

check = extract(source, -99.16, 19.44)
assert check["z_m"] == 2229 and check["fila_base0"] == 7 and check["columna_base0"] == 7

def url_for(lon, lat):
    c = cfg["CEM"]
    d = c["recorte_grados_por_lado"]
    params = {"request": "GetCoverage", "service": "WCS", "version": "1.0.0",
              "coverage": c["capa_WCS"], "crs": "epsg:4326",
              "bbox": f"{lon-d:.12f},{lat-d:.12f},{lon+d:.12f},{lat+d:.12f}",
              "resx": c["resx_resy_grados"], "resy": c["resx_resy_grados"], "format": "GeoTIFF"}
    return c["WCS"] + urllib.parse.urlencode(params)

parser = argparse.ArgumentParser()
parser.add_argument("--only", help="Código de una estación para probar acceso sin consultar las demás")
args = parser.parse_args()
entries = []
for s in annual["estaciones"]:
    if args.only and s["codigo"] != args.only:
        continue
    lon, lat = float(s["longitud_ficha"]), float(s["latitud_ficha"])
    path = OUT / f'{s["codigo"]}_{s["uid"].split(":")[-1]}.tif'
    origin = "recorte_nuevo_v2"
    if path.exists():
        origin = "recorte_v2_local"
    else:
        # El recorte anterior se reutiliza si cubre un objetivo; en esta red no cubre ninguno.
        old = extract(source, lon, lat)
        if old is not None:
            path = source
            origin = "recorte_conservado"
        else:
            url = url_for(lon, lat)
            request = urllib.request.Request(url, headers={"User-Agent": "AirGeoMX-CEM3-v2/1.0"})
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    body = response.read(1000001)
                    status = response.status
                    content_type = response.headers.get("Content-Type")
                if status != 200 or len(body) > 1000000 or not body.startswith((b"II*\x00", b"MM\x00*")):
                    raise ValueError(f"respuesta no GeoTIFF: HTTP {status}, tipo {content_type}, bytes {len(body)}")
                partial = path.with_suffix(".partial")
                partial.write_bytes(body)
                try:
                    extract(partial, lon, lat)
                    partial.replace(path)
                finally:
                    partial.unlink(missing_ok=True)
            except Exception as exc:
                (HERE / "error_acceso_CEM.json").write_text(json.dumps({"codigo": s["codigo"], "uid": s["uid"], "url": url, "error": str(exc), "sin_reintento": True}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                raise SystemExit(f"Acceso CEM falló para {s['codigo']}: {exc}")
    result = extract(path, lon, lat)
    entries.append({"uid": s["uid"], "codigo": s["codigo"], "lon": lon, "lat": lat,
                    "url_solicitud": url_for(lon, lat) if path != source else None,
                    "origen": origin, "archivo": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "sha256": sha(path), **result})
    print(f'{s["codigo"]}: {result["z_m"]} m ({origin})', flush=True)

if not args.only:
    assert len(entries) == 32 and len({e["uid"] for e in entries}) == 32
    (HERE / "elevaciones_CEM3_32.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    import csv
    with (HERE / "elevaciones_CEM3_32.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["uid", "codigo", "lon", "lat", "z_m", "NoData", "fila_base0", "columna_base0", "tamano", "EPSG", "origen", "archivo", "sha256", "url_solicitud"])
        w.writeheader()
        for e in entries:
            w.writerow({k: json.dumps(e[k]) if k == "tamano" else e[k] for k in w.fieldnames})

"""Adquisición reanudable de un original 2024 por UID con un máximo de dos intentos."""
import argparse
import datetime as dt
import hashlib
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = HERE / 'originales_anuales'
LOG = HERE / 'procedencia'
sha = lambda b: hashlib.sha256(b).hexdigest()


def checked_config():
    prep = ROOT / 'preparacion_temporal_o3_2024_v1'
    for name in ('congelacion_preconsulta.json', 'configuracion_2023_congelada.json', 'plan_bloques_2024.json'):
        assert (HERE / name).read_bytes() == (prep / name).read_bytes(), name
    freeze = json.loads((HERE / 'congelacion_preconsulta.json').read_text(encoding='utf-8'))
    cfg = json.loads((HERE / 'configuracion_2023_congelada.json').read_text(encoding='utf-8'))
    assert sha((HERE / 'configuracion_2023_congelada.json').read_bytes()) == freeze['configuracion_2023_sha256_archivo']
    assert len(cfg['estaciones']) == 32 and [s['uid'] for s in cfg['estaciones']] == freeze['estaciones_uid']
    files = {'base': 'base_anual_2023/base_o3_2023.csv',
             'decisiones': 'diagnostico_red_anual_2023/decisiones_estaciones.csv',
             'red': 'diagnostico_red_anual_2023/configuracion_red.json',
             'reglas': 'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json'}
    for label, rel in files.items():
        assert sha((ROOT / rel).read_bytes()) == freeze['sha256_insumos_2023'][label], label
    for item in freeze['codigo_2023'].values():
        assert sha((ROOT / item['ruta']).read_bytes()) == item['sha256'], item['ruta']
    return cfg


def source_request(station, alternate=False):
    sid = station['uid'].split(':')[-1]
    source = ('SCICA_actual' if station['fuente'] == 'SINAICA_V' else 'SINAICA_V') if alternate else station['fuente']
    if source == 'SINAICA_V':
        url = 'https://sinaica.inecc.gob.mx/pags/datGrafs.php'
        params = {'estacionId': sid, 'param': 'O3', 'fechaIni': '2024-01-01',
                  'rango': '2024-12-31', 'tipoDatos': 'V', 'datoBase': '0'}
        ext = '.html'
    else:
        plan = json.loads((ROOT / 'AirGeoMX_Viabilidad_Anual_2023_v1/plan_bloques_2023.json').read_text(encoding='utf-8'))
        block = next(b for b in plan['bloques'] if str(b['id_sinaica']) == sid)
        assert block['codigo'] == station['codigo']
        url = 'https://sinaica.inecc.gob.mx/scica/getDataDesc.php'
        params = {**block['parametros'], 'datosBusq[yIni]': '2024', 'datosBusq[yFin]': '2024'}
        ext = '.json'
    tag = f"{station['codigo']}_{sid}_{source}{'_alternativa' if alternate else ''}_O3_2024"
    return source, url, params, tag, ext


def parse(body, sid, source):
    text = body.decode('utf-8-sig')
    if source == 'SINAICA_V':
        match = re.search(r'var dat = (\[.*?\]);', text, re.S)
        if not match:
            raise ValueError('No se encontró el arreglo V; posible HTML de error')
        rows = json.loads(match.group(1))
        value_field = 'valor'
    else:
        rows = json.loads(text)
        value_field = sid
    if not isinstance(rows, list):
        raise ValueError('Respuesta no es lista de filas')
    seen = set()
    numeric = nulls = zeros = 0
    for row in rows:
        day = row.get('fecha')
        hour = row.get('hora')
        if not isinstance(day, str) or not day.startswith('2024-'):
            raise ValueError('Fecha fuera de 2024')
        dt.date.fromisoformat(day)
        if type(hour) is not int or not 0 <= hour <= 23:
            raise ValueError('Hora inválida')
        key = (day, hour)
        if key in seen:
            raise ValueError('Etiqueta duplicada')
        seen.add(key)
        if value_field not in row:
            raise ValueError('Columna de concentración ausente')
        if source == 'SINAICA_V':
            if row.get('id') != sid + 'O3' + day[2:].replace('-', '') + f'{hour:02d}':
                raise ValueError('ID de fila no coincide')
        elif row.get('parametro') != 'O3':
            raise ValueError('Parámetro no es O3')
        value = row[value_field]
        if value is None:
            nulls += 1
        elif type(value) in (float, int) and math.isfinite(value) and value >= 0:
            numeric += 1
            zeros += (value == 0)
        else:
            raise ValueError('Concentración inválida o negativa')
    if len(seen) > 8784:
        raise ValueError('Más etiquetas que el año bisiesto')
    return {'filas': len(rows), 'numericos': numeric, 'nulos_publicados': nulls,
            'ceros': zeros, 'etiquetas_no_recuperadas': 8784-len(rows)}


def fetch_unit():
    path = HERE / 'contexto_unidad_actual.js'
    if not path.exists():
        url = 'https://sinaica.inecc.gob.mx/lib/libd/valid.js'
        with urllib.request.urlopen(url, timeout=30) as r:
            if r.status != 200:
                raise ValueError('Unidad: HTTP inesperado')
            body = r.read()
            headers = dict(r.headers)
        path.write_bytes(body)
        (HERE / 'contexto_unidad_actual.procedencia.json').write_text(json.dumps({
            'url': url, 'fecha_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
            'http': 200, 'headers': headers, 'bytes': len(body), 'sha256': sha(body)},
            ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    body = path.read_bytes()
    record = json.loads((HERE / 'contexto_unidad_actual.procedencia.json').read_text(encoding='utf-8'))
    assert sha(body) == record['sha256']
    if not re.search(r'case\s+["\']O3["\']\s*:(?:(?!return)[\s\S])*?return\s+["\']ppm["\']', body.decode('utf-8-sig')):
        raise ValueError('Unidad O3 actual no acreditada como ppm')
    return record['sha256']


def acquire(station, unit_hash, alternate=False):
    sid = station['uid'].split(':')[-1]
    source, url, params, tag, ext = source_request(station, alternate)
    path = RAW / (tag + ext)
    log_path = LOG / (tag + '.json')
    log = json.loads(log_path.read_text(encoding='utf-8')) if log_path.exists() else {
        'uid': station['uid'], 'codigo': station['codigo'], 'source': source,
        'alternativa': alternate, 'url': url, 'parametros': params,
        'unidad': 'ppm', 'unidad_contexto_sha256': unit_hash,
        'zona_horaria_verificada': None, 'intentos_red': []}
    assert log['uid'] == station['uid'] and log['url'] == url and log['parametros'] == params
    if path.exists():
        body = path.read_bytes()
        if log.get('sha256') != sha(body):
            raise ValueError(f'Original presente sin manifiesto coincidente: {path}')
        checks = parse(body, sid, source)
        assert checks == log['validacion']
        return log
    if path.with_suffix(path.suffix + '.partial').exists():
        raise ValueError(f'Parcial existente; inspeccionar: {path}')
    if len(log['intentos_red']) >= 2:
        return log
    attempt = {'fecha_utc': dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode())
        with urllib.request.urlopen(req, timeout=90) as response:
            attempt['http'] = response.status
            attempt['headers'] = dict(response.headers)
            body = response.read()
        attempt.update(bytes=len(body), sha256=sha(body))
        if attempt['http'] != 200:
            raise ValueError(f"HTTP {attempt['http']}")
        checks = parse(body, sid, source)
        temp = path.with_suffix(path.suffix + '.partial')
        temp.write_bytes(body)
        temp.replace(path)
        log.update(archivo=path.relative_to(HERE).as_posix(), sha256=sha(body),
                   validacion=checks, estado='verificado_con_filas' if checks['filas'] else 'respuesta_vacia_verificada')
    except Exception as exc:
        attempt['error'] = f'{type(exc).__name__}: {exc}'
        log['estado'] = 'acceso_o_estructura_pendiente'
    log['intentos_red'].append(attempt)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return log


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--codigos', nargs='*')
    parser.add_argument('--alternativa', action='store_true', help='Consulta una vez la otra ruta oficial sin sustituir la fuente principal')
    args = parser.parse_args()
    cfg = checked_config()
    RAW.mkdir(exist_ok=True)
    LOG.mkdir(exist_ok=True)
    unit_hash = fetch_unit()
    stations = cfg['estaciones']
    if args.codigos:
        if set(args.codigos) - {s['codigo'] for s in stations}:
            raise ValueError('Código fuera de la red fija')
        stations = [s for s in stations if s['codigo'] in args.codigos]
    for station in stations:
        try:
            result = acquire(station, unit_hash, args.alternativa)
            print(station['codigo'], result['source'], result['estado'], result.get('validacion', {}), flush=True)
        except Exception as exc:
            print(station['codigo'], 'BLOQUEADO', str(exc), flush=True)


if __name__ == '__main__':
    main()

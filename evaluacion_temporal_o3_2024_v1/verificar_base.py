"""Puerta independiente de integridad de la base 2024, sin predicciones."""
import calendar
import collections
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    from adquirir import checked_config, parse
    cfg = checked_config()
    manifest = json.loads((HERE / 'base_o3_2024.manifiesto.json').read_text(encoding='utf-8'))
    assert manifest['configuracion_firma_2023'] == cfg['firma_sha256']
    assert sha(HERE / 'base_o3_2024.csv') == manifest['base_sha256']
    assert sha(HERE / 'disponibilidad_mensual.csv') == manifest['disponibilidad_mensual_sha256']
    assert sha(HERE / 'cotejo_muestra.csv') == manifest['cotejo_muestra_sha256']
    assert len(manifest['fuentes']) == 32
    for source in manifest['fuentes']:
        path = HERE / source['archivo']
        assert sha(path) == source['sha256']
        assert parse(path.read_bytes(), source['uid'].split(':')[-1], source['fuente']) == source['validacion']
    summary = collections.Counter()
    station_month = collections.defaultdict(collections.Counter)
    seen = set()
    with (HERE / 'base_o3_2024.csv').open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            uid, day, hour = row['estacion_uid'], row['fecha_publicada'], int(row['hora_publicada'])
            assert uid in {s['uid'] for s in cfg['estaciones']}
            assert day.startswith('2024-') and 0 <= hour <= 23
            key = (uid, day, hour)
            assert key not in seen
            seen.add(key)
            state = row['estado_valor']
            assert state in ('numerico', 'nulo_publicado', 'etiqueta_no_recuperada')
            if state == 'numerico':
                assert row['concentracion_ppm'] != '' and row['archivo_fuente'] and row['sha256_fuente']
            elif state == 'nulo_publicado':
                assert row['concentracion_ppm'] == '' and row['archivo_fuente'] and row['sha256_fuente']
            else:
                assert row['concentracion_ppm'] == '' and not row['archivo_fuente'] and not row['sha256_fuente']
            summary[state] += 1
            station_month[(uid, day[:7])][state] += 1
    assert len(seen) == 32 * 8784 == manifest['filas']
    assert dict(summary) == manifest['totales']
    with (HERE / 'disponibilidad_mensual.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 384
    for row in rows:
        c = station_month[(row['uid'], row['mes'])]
        assert c['numerico'] == int(row['numericos'])
        assert c['nulo_publicado'] == int(row['nulos_publicados'])
        assert c['etiqueta_no_recuperada'] == int(row['etiquetas_no_recuperadas'])
        assert sum(c.values()) == int(row['esperadas']) == calendar.monthrange(2024, int(row['mes'][-2:]))[1]*24
    print('base verificada', len(seen), dict(summary))


if __name__ == '__main__':
    main()

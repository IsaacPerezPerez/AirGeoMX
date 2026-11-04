"""Construye 32 x 8784 claves de 2024 distinguiendo nulo de no recuperado."""
import calendar
import collections
import csv
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path

from adquirir import HERE, ROOT, checked_config, parse, sha

OUT = HERE / 'base_o3_2024.csv'
MANIFEST = HERE / 'base_o3_2024.manifiesto.json'
FIELDS = ['estacion_uid', 'codigo', 'red', 'fuente_fijada', 'fecha_publicada',
          'hora_publicada', 'estado_valor', 'concentracion_ppm', 'id_registro_original',
          'fila_original_indice', 'archivo_fuente', 'sha256_fuente', 'unidad_contexto_sha256']


def get_rows(body, source):
    if source == 'SINAICA_V':
        match = re.search(r'var dat = (\[.*?\]);', body.decode('utf-8-sig'), re.S)
        assert match
        return json.loads(match.group(1))
    return json.loads(body.decode('utf-8-sig'))


def main():
    cfg = checked_config()
    prep = ROOT / 'preparacion_temporal_o3_2024_v1'
    sample = json.loads((prep / 'comprobacion_muestra.json').read_text(encoding='utf-8'))
    assert sample['configuracion_preconsulta_sha256'] == sha((HERE / 'congelacion_preconsulta.json').read_bytes())
    samples = {(r['uid'], r['fecha_muestra']): r for r in sample['registros'] if r['tipo'] == 'dia'}
    assert len(samples) == 128
    unit_info = json.loads((HERE / 'contexto_unidad_actual.procedencia.json').read_text(encoding='utf-8'))
    assert sha((HERE / 'contexto_unidad_actual.js').read_bytes()) == unit_info['sha256']
    if OUT.exists() or MANIFEST.exists():
        if not (OUT.exists() and MANIFEST.exists()):
            raise ValueError('Base parcial; inspeccionar')
        saved = json.loads(MANIFEST.read_text(encoding='utf-8'))
        if saved['base_sha256'] != sha(OUT.read_bytes()):
            raise ValueError('Base existente cambió')
        print('Base existente verificada y conservada', OUT)
        return
    if OUT.with_suffix('.csv.partial').exists():
        raise ValueError('Parcial existente; inspeccionar')
    monthly = []
    source_manifest = []
    overlap = []
    total = collections.Counter()
    temp = OUT.with_suffix('.csv.partial')
    with temp.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for station in cfg['estaciones']:
            uid = station['uid']
            sid = uid.split(':')[-1]
            path = HERE / 'procedencia' / f"{station['codigo']}_{sid}_{station['fuente']}_O3_2024.json"
            log = json.loads(path.read_text(encoding='utf-8'))
            assert log['uid'] == uid and log['source'] == station['fuente']
            assert log['estado'] in ('verificado_con_filas', 'respuesta_vacia_verificada')
            original = HERE / log['archivo']
            body = original.read_bytes()
            assert sha(body) == log['sha256']
            assert parse(body, sid, station['fuente']) == log['validacion']
            assert log['unidad'] == 'ppm' and log['unidad_contexto_sha256'] == unit_info['sha256']
            raw = get_rows(body, station['fuente'])
            records = {(r['fecha'], r['hora']): (i, r) for i, r in enumerate(raw)}
            assert len(records) == len(raw)
            source_manifest.append({'uid': uid, 'codigo': station['codigo'], 'fuente': station['fuente'],
                                    'archivo': log['archivo'], 'sha256': log['sha256'],
                                    'estado': log['estado'], 'validacion': log['validacion']})
            for day in ('2024-01-15', '2024-02-29', '2024-07-15', '2024-10-15'):
                sample_rec = samples[uid, day]
                sample_path = prep / sample_rec['archivo']
                sample_body = sample_path.read_bytes()
                assert sha(sample_body) == sample_rec['sha256']
                sample_rows = get_rows(sample_body, 'SINAICA_V')
                mismatch = common = 0
                for r in sample_rows:
                    annual = records.get((day, r['hora']))
                    if annual is not None:
                        common += 1
                        mismatch += annual[1].get(sid if station['fuente'] != 'SINAICA_V' else 'valor') != r['valor']
                overlap.append({'uid': uid, 'codigo': station['codigo'], 'fuente_anual': station['fuente'],
                                'fecha': day, 'filas_muestra_v': len(sample_rows), 'filas_comunes': common,
                                'valores_distintos': mismatch, 'sha256_muestra_v': sample_rec['sha256']})
            for month in range(1, 13):
                counts = collections.Counter()
                for day_num in range(1, calendar.monthrange(2024, month)[1] + 1):
                    day = f'2024-{month:02d}-{day_num:02d}'
                    for hour in range(24):
                        item = records.get((day, hour))
                        if item is None:
                            status, value, record_id, index = 'etiqueta_no_recuperada', '', '', ''
                        else:
                            index, row = item
                            v = row.get(sid if station['fuente'] != 'SINAICA_V' else 'valor')
                            status = 'nulo_publicado' if v is None else 'numerico'
                            value = '' if v is None else v
                            record_id = row.get('id', '')
                        counts[status] += 1
                        total[status] += 1
                        writer.writerow({'estacion_uid': uid, 'codigo': station['codigo'], 'red': station['red'],
                                         'fuente_fijada': station['fuente'], 'fecha_publicada': day,
                                         'hora_publicada': hour, 'estado_valor': status,
                                         'concentracion_ppm': value, 'id_registro_original': record_id,
                                         'fila_original_indice': index if item is not None else '',
                                         'archivo_fuente': log['archivo'] if item is not None else '',
                                         'sha256_fuente': log['sha256'] if item is not None else '',
                                         'unidad_contexto_sha256': unit_info['sha256'] if item is not None else ''})
                monthly.append({'uid': uid, 'codigo': station['codigo'], 'red': station['red'],
                                'mes': f'2024-{month:02d}', 'esperadas': calendar.monthrange(2024, month)[1]*24,
                                'numericos': counts['numerico'], 'nulos_publicados': counts['nulo_publicado'],
                                'etiquetas_no_recuperadas': counts['etiqueta_no_recuperada'],
                                'estado_fuente': log['estado']})
    os.replace(temp, OUT)
    with (HERE / 'disponibilidad_mensual.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(monthly[0]))
        writer.writeheader(); writer.writerows(monthly)
    with (HERE / 'cotejo_muestra.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(overlap[0]))
        writer.writeheader(); writer.writerows(overlap)
    manifest = {'periodo': '2024', 'configuracion_firma_2023': cfg['firma_sha256'],
                'congelacion_sha256': sha((HERE / 'congelacion_preconsulta.json').read_bytes()),
                'unidad_contexto_sha256': unit_info['sha256'], 'fuentes': source_manifest,
                'totales': dict(total), 'filas': sum(total.values()),
                'base_sha256': sha(OUT.read_bytes()),
                'disponibilidad_mensual_sha256': sha((HERE / 'disponibilidad_mensual.csv').read_bytes()),
                'cotejo_muestra_sha256': sha((HERE / 'cotejo_muestra.csv').read_bytes())}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('base', manifest['filas'], dict(total), 'sha256', manifest['base_sha256'])
    print('solapamiento', sum(x['filas_comunes'] for x in overlap), 'discrepancias', sum(x['valores_distintos'] for x in overlap))


if __name__ == '__main__':
    main()

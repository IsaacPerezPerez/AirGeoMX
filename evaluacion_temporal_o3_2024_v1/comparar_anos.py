"""Comparación descriptiva con los resultados cerrados de 2023."""
import collections
import csv
import hashlib
import json
import math
from pathlib import Path

from resumir import HERE, ROOT, ZONE_FILE, metrics, sha, write_csv

OLD = ROOT / 'evaluacion_anual_o3_2023_v1'
NEW = HERE / 'resultados'


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    cfg = json.loads((HERE / 'configuracion_2023_congelada.json').read_text(encoding='utf-8'))
    zones = {r['objetivo_uid']: r['zona'] for r in json.loads(ZONE_FILE.read_text(encoding='utf-8'))}
    assert set(zones) == {s['uid'] for s in cfg['estaciones']}
    c23 = {r['objetivo_uid']: r for r in read_csv(OLD / 'resultados/cobertura_anual.csv')}
    c24 = {r['ambito']: r for r in read_csv(NEW / 'cobertura_estacion_anual.csv')}
    m23 = {(r['objetivo_uid'], r['modelo']): r for r in read_csv(OLD / 'resultados/metricas_anual.csv')}
    m24 = {(r['ambito'], r['modelo']): r for r in read_csv(NEW / 'metricas_estacion_anual.csv')
           if r['agregacion'] == 'por_observacion'}
    station_rows = []
    for year in (2023, 2024):
        for s in cfg['estaciones']:
            uid = s['uid']; c = (c23 if year == 2023 else c24)[uid]
            data = {'anio': year, 'uid': uid, 'codigo': s['codigo'], 'zona': zones[uid],
                    'etiquetas': int(c['etiquetas'] if year == 2023 else c['casos']),
                    'referencia_numerica': int(c['referencia_disponible'] if year == 2023 else c['referencia_numerico']),
                    'nulos_publicados': (int(c['etiquetas'])-int(c['referencia_disponible'])) if year == 2023 else int(c['referencia_nulo_publicado']),
                    'etiquetas_no_recuperadas': 0 if year == 2023 else int(c['referencia_etiqueta_no_recuperada']),
                    'emisiones': int(c['emision']), 'evaluables': int(c['evaluable']),
                    'emisiones_sin_referencia': int(c['emision_sin_referencia']),
                    'abstenciones': int(c['abstencion'])}
            for model in ('NN', 'IDW_p2'):
                x = (m23 if year == 2023 else m24)[uid, model]
                data[f'n_{model}'] = int(x['n'])
                for metric in ('MAE_ppm', 'RMSE_ppm', 'sesgo_ppm'):
                    data[f'{metric}_{model}'] = x[metric]
            assert data['n_NN'] == data['n_IDW_p2'] == data['evaluables']
            station_rows.append(data)
    write_csv(NEW / 'comparacion_estaciones_2023_2024.csv', station_rows)

    zone_uids = collections.defaultdict(list)
    for s in cfg['estaciones']:
        zone_uids[zones[s['uid']]].append(s['uid'])
    donor23 = collections.Counter()
    zone_errors23 = collections.defaultdict(lambda: {'NN': [], 'IDW_p2': []})
    rows23 = 0
    for month in range(1, 13):
        path = OLD / 'bloques' / f'2023-{month:02d}' / 'predicciones.csv'
        manifest = json.loads((path.parent / 'manifiesto.json').read_text(encoding='utf-8'))
        assert manifest['predicciones_sha256'] == sha(path)
        assert manifest['configuracion_sha256'] == cfg['firma_sha256']
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                zone = zones[row['objetivo_uid']]
                if row['evaluable'] == '1':
                    zone_errors23[zone]['NN'].append(float(row['error_nn_ppm']))
                    zone_errors23[zone]['IDW_p2'].append(float(row['error_idw_p2_ppm']))
                if row['emision'] == '1':
                    for donor in json.loads(row['donantes_json']):
                        donor23[donor['uid']] += 1
                rows23 += 1
    assert rows23 == 32*8760
    donor24 = {r['uid']: int(r['selecciones_emision']) for r in read_csv(NEW / 'donantes_anual.csv')}
    donor_rows = [{'uid': s['uid'], 'codigo': s['codigo'], 'zona': zones[s['uid']],
                   'selecciones_emision_2023': donor23[s['uid']],
                   'selecciones_emision_2024': donor24[s['uid']],
                   'diferencia': donor24[s['uid']]-donor23[s['uid']]}
                  for s in cfg['estaciones']]
    write_csv(NEW / 'comparacion_donantes_2023_2024.csv', donor_rows)

    z24metric = {(r['ambito'], r['modelo'], r['agregacion']): r for r in read_csv(NEW / 'metricas_zona_anual.csv')}
    zone_rows = []
    for year in (2023, 2024):
        for zone, uids in sorted(zone_uids.items()):
            ss = [r for r in station_rows if int(r['anio']) == year and r['uid'] in uids]
            out = {'anio': year, 'zona': zone, 'estaciones_fijas': len(uids),
                   'estaciones_evaluables': sum(r['evaluables'] > 0 for r in ss)}
            for field in ('etiquetas', 'referencia_numerica', 'nulos_publicados',
                          'etiquetas_no_recuperadas', 'emisiones', 'evaluables',
                          'emisiones_sin_referencia', 'abstenciones'):
                out[field] = sum(r[field] for r in ss)
            for model in ('NN', 'IDW_p2'):
                if year == 2023:
                    pooled = metrics(zone_errors23[zone][model])
                    active = [r for r in ss if r[f'n_{model}']]
                    equal = {key: math.fsum(float(r[f'{key}_{model}']) for r in active)/len(active)
                             if active else None for key in ('MAE_ppm', 'RMSE_ppm', 'sesgo_ppm')}
                else:
                    pooled = z24metric[zone, model, 'por_observacion']
                    equal = z24metric[zone, model, 'igual_peso_estacion']
                out[f'n_{model}'] = int(pooled['n'])
                for field in ('MAE_ppm', 'RMSE_ppm', 'sesgo_ppm'):
                    out[f'{field}_{model}_agrupado'] = pooled[field]
                    out[f'{field}_{model}_igual_estacion'] = equal[field]
            zone_rows.append(out)
    write_csv(NEW / 'comparacion_zonas_2023_2024.csv', zone_rows)

    old_month_rows = read_csv(OLD / 'resultados/cobertura_mensual.csv')
    new_month_rows = read_csv(NEW / 'cobertura_estacion_mensual.csv')
    month_rows = []
    for year, rows in ((2023, old_month_rows), (2024, new_month_rows)):
        for month in range(1, 13):
            period = f'{year}-{month:02d}'
            rset = [r for r in rows if r['periodo'] == period]
            assert len(rset) == 32
            month_rows.append({'anio': year, 'mes': month, 'etiquetas': sum(int(r['etiquetas'] if year == 2023 else r['casos']) for r in rset),
                               'referencia_numerica': sum(int(r['referencia_disponible'] if year == 2023 else r['referencia_numerico']) for r in rset),
                               'etiquetas_no_recuperadas': 0 if year == 2023 else sum(int(r['referencia_etiqueta_no_recuperada']) for r in rset),
                               'emisiones': sum(int(r['emision']) for r in rset),
                               'evaluables': sum(int(r['evaluable']) for r in rset),
                               'abstenciones': sum(int(r['abstencion']) for r in rset)})
    write_csv(NEW / 'comparacion_mensual_2023_2024.csv', month_rows)
    paired = []
    shared = [s['uid'] for s in cfg['estaciones']
              if int(m23[s['uid'], 'NN']['n']) > 0 and int(m24[s['uid'], 'NN']['n']) > 0]
    for year in (2023, 2024):
        for model in ('NN', 'IDW_p2'):
            records = [(m23 if year == 2023 else m24)[uid, model] for uid in shared]
            paired.append({'anio': year, 'modelo': model, 'estaciones_compartidas': len(shared),
                           'uid_compartidos': ';'.join(shared),
                           'n_total': sum(int(r['n']) for r in records),
                           **{key: math.fsum(float(r[key]) for r in records)/len(records)
                              for key in ('MAE_ppm', 'RMSE_ppm', 'sesgo_ppm')}})
    write_csv(NEW / 'comparacion_estaciones_compartidas.csv', paired)
    print('2023 filas', rows23, '2024 filas', sum(r['etiquetas'] for r in station_rows if r['anio']==2024))
    for r in zone_rows:
        print(r['anio'], r['zona'], 'estaciones', r['estaciones_evaluables'], '/', r['estaciones_fijas'],
              'evaluables', r['evaluables'], 'referencias', r['referencia_numerica'])


if __name__ == '__main__':
    main()

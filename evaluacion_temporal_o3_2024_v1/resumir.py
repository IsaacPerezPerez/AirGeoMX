"""Resume casos idénticos para NN e IDW, con zonas descriptivas previas de 2023."""
import collections
import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZONE_FILE = ROOT / 'viabilidad_loso_ambiental_2023_v1/mascaras_loso_32.json'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


class Group:
    def __init__(self):
        self.counts = collections.Counter()
        self.errors = {'NN': [], 'IDW_p2': []}

    def add(self, row):
        c = self.counts
        c['casos'] += 1
        c['referencia_' + row['referencia_estado']] += 1
        for field in ('emision', 'evaluable', 'emision_sin_referencia', 'abstencion'):
            c[field] += int(row[field])
        if row['motivo_abstencion']:
            c['motivo_' + row['motivo_abstencion']] += 1
        if row['evaluable'] == '1':
            self.errors['NN'].append(float(row['error_nn_ppm']))
            self.errors['IDW_p2'].append(float(row['error_idw_p2_ppm']))


def metrics(errors):
    n = len(errors)
    return {'n': n, 'MAE_ppm': math.fsum(abs(x) for x in errors)/n if n else None,
            'RMSE_ppm': math.sqrt(math.fsum(x*x for x in errors)/n) if n else None,
            'sesgo_ppm': math.fsum(errors)/n if n else None}


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def main():
    cfg = json.loads((HERE / 'configuracion_2023_congelada.json').read_text(encoding='utf-8'))
    run = json.loads((HERE / 'configuracion_ejecucion.json').read_text(encoding='utf-8'))
    assert run['base_sha256'] == sha(HERE / 'base_o3_2024.csv')
    zone_raw = json.loads(ZONE_FILE.read_text(encoding='utf-8'))
    zones = {r['objetivo_uid']: r['zona'] for r in zone_raw}
    assert set(zones) == {s['uid'] for s in cfg['estaciones']}
    codes = {s['uid']: s['codigo'] for s in cfg['estaciones']}
    groups = collections.defaultdict(Group)
    donors = collections.Counter()
    selected = collections.Counter()
    total = 0
    for month in range(1, 13):
        name = f'2024-{month:02d}'
        path = HERE / 'bloques' / name / 'predicciones.csv'
        manifest = json.loads((path.parent / 'manifiesto.json').read_text(encoding='utf-8'))
        assert manifest['mes'] == name and manifest['ejecucion_sha256'] == sha(HERE / 'configuracion_ejecucion.json')
        assert manifest['predicciones_sha256'] == sha(path)
        assert manifest['base_sha256'] == run['base_sha256']
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                uid = row['objetivo_uid']; zone = zones[uid]
                assert row['mes'] == name and row['fecha'].startswith(name)
                assert (row['error_nn_ppm'] != '') == (row['error_idw_p2_ppm'] != '') == (row['evaluable'] == '1')
                assert int(row['emision']) + int(row['abstencion']) == 1
                assert int(row['evaluable']) + int(row['emision_sin_referencia']) == int(row['emision'])
                assert row['referencia_estado'] in ('numerico', 'nulo_publicado', 'etiqueta_no_recuperada')
                trace = json.loads(row['donantes_json'])
                assert all(t['uid'] != uid for t in trace)
                assert len(trace) == int(row['n_seleccionados'])
                if row['emision'] == '1':
                    assert len(trace) == 5
                    assert abs(math.fsum(t['peso_idw_p2'] for t in trace)-1) < 1e-12
                    for t in trace:
                        donors[t['uid']] += 1
                for t in trace:
                    selected[t['uid']] += 1
                for key in (('estacion_anual', uid), ('estacion_mensual', name, uid),
                            ('zona_anual', zone), ('zona_mensual', name, zone),
                            ('global_anual', '2024'), ('global_mensual', name)):
                    groups[key].add(row)
                total += 1
    assert total == 32*8784
    out = HERE / 'resultados'
    out.mkdir(exist_ok=True)
    stations_by_zone = collections.defaultdict(list)
    for s in cfg['estaciones']:
        stations_by_zone[zones[s['uid']]].append(s['uid'])
    scopes = {
        'estacion_anual': [('2024', s['uid'], [s['uid']]) for s in cfg['estaciones']],
        'estacion_mensual': [(f'2024-{m:02d}', s['uid'], [s['uid']]) for m in range(1,13) for s in cfg['estaciones']],
        'zona_anual': [('2024', z, uids) for z,uids in sorted(stations_by_zone.items())],
        'zona_mensual': [(f'2024-{m:02d}', z, uids) for m in range(1,13) for z,uids in sorted(stations_by_zone.items())],
        'global_anual': [('2024', 'todas', list(codes))],
        'global_mensual': [(f'2024-{m:02d}', 'todas', list(codes)) for m in range(1,13)]}
    annual = {}
    for scope, targets in scopes.items():
        cover, metric_rows = [], []
        for period, target, members in targets:
            key = ((scope, period) if scope == 'global_anual' else
                   (scope, period) if scope == 'global_mensual' else
                   (scope, target) if scope.endswith('anual') else (scope, period, target))
            g = groups[key]
            base = {'periodo': period, 'ambito': target, 'codigo': codes.get(target, ''),
                    'zona': zones.get(target, target if 'zona' in scope else '')}
            c = g.counts
            cover.append({**base, 'estaciones_fijas': len(members),
                          **{k: c[k] for k in ('casos', 'referencia_numerico', 'referencia_nulo_publicado',
                                               'referencia_etiqueta_no_recuperada', 'emision', 'evaluable',
                                               'emision_sin_referencia', 'abstencion', 'motivo_donantes_disponibles_menor_k',
                                               'motivo_sin_geometria_suficiente', 'motivo_borde', 'motivo_exterior')},
                          'cobertura_emision_pct': 100*c['emision']/c['casos'],
                          'cobertura_evaluable_pct': 100*c['evaluable']/c['casos']})
            for model in ('NN', 'IDW_p2'):
                pooled = metrics(g.errors[model])
                station_stats = [metrics(groups[('estacion_anual', uid) if scope.endswith('anual')
                                               else ('estacion_mensual', period, uid)].errors[model])
                                 for uid in members]
                evaluable_stations = [x for x in station_stats if x['n']]
                equal = {k: math.fsum(x[k] for x in evaluable_stations)/len(evaluable_stations)
                         if evaluable_stations else None for k in ('MAE_ppm', 'RMSE_ppm', 'sesgo_ppm')}
                metric_rows.append({**base, 'modelo': model, 'agregacion': 'por_observacion',
                                    'estaciones_evaluables': len(evaluable_stations), **pooled})
                metric_rows.append({**base, 'modelo': model, 'agregacion': 'igual_peso_estacion',
                                    'estaciones_evaluables': len(evaluable_stations), 'n': pooled['n'], **equal})
        write_csv(out / f'cobertura_{scope}.csv', cover)
        write_csv(out / f'metricas_{scope}.csv', metric_rows)
        if scope == 'global_anual':
            annual = {'cobertura': cover[0], 'metricas': metric_rows}
    donor_rows = [{'uid': uid, 'codigo': codes[uid], 'zona': zones[uid],
                   'selecciones_emision': donors[uid], 'selecciones_total': selected[uid]}
                  for uid in codes]
    write_csv(out / 'donantes_anual.csv', donor_rows)
    summary = {'configuracion_2023_firma': cfg['firma_sha256'], 'ejecucion_sha256': sha(HERE / 'configuracion_ejecucion.json'),
               'base_sha256': run['base_sha256'], 'zona_fuente': ZONE_FILE.relative_to(ROOT).as_posix(),
               'zona_sha256': sha(ZONE_FILE), 'filas': total, 'anual': annual,
               'nota': 'Cinco estaciones sin etiquetas recuperadas; métricas condicionadas a fuentes recuperadas y reloj común no verificado'}
    (out / 'resumen.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(annual, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

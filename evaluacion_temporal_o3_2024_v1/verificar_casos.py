"""Recalcula casos de frontera a partir de la base, sin usar la decisión guardada."""
import csv
import json
import math
from pathlib import Path

import evaluar

HERE = Path(__file__).resolve().parent


def main():
    cfg, stations, decisions, rules, xy = evaluar.setup()
    values, _, states = evaluar.load_base(stations)
    codes = [s['codigo'] for s in stations]
    by_uid = {s['uid']: j for j, s in enumerate(stations)}
    by_code = {s['codigo']: j for j, s in enumerate(stations)}
    selected = {}
    wanted = {'bisiesto_h00', 'bisiesto_h12', 'bisiesto_h23', 'nulo_publicado',
              'etiqueta_no_recuperada', 'emision_sin_referencia',
              'abstencion_exterior', 'abstencion_menos_k', 'cero_numerico', 'evaluable'}
    for month in range(1, 13):
        path = HERE / 'bloques' / f'2024-{month:02d}' / 'predicciones.csv'
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                labels = set()
                if row['fecha'] == '2024-02-29' and row['hora'] in ('0', '12', '23'):
                    labels.add('bisiesto_h' + row['hora'].zfill(2))
                if row['referencia_estado'] in ('nulo_publicado', 'etiqueta_no_recuperada'):
                    labels.add(row['referencia_estado'])
                if row['emision_sin_referencia'] == '1': labels.add('emision_sin_referencia')
                if row['motivo_abstencion'] == 'exterior': labels.add('abstencion_exterior')
                if row['motivo_abstencion'] == 'donantes_disponibles_menor_k': labels.add('abstencion_menos_k')
                if row['evaluable'] == '1': labels.add('evaluable')
                if row['observacion_ppm'] == '0.0': labels.add('cero_numerico')
                for label in sorted(labels & (wanted - set(selected))):
                    selected[label] = row
                if len(selected) == len(wanted): break
        if len(selected) == len(wanted): break
    assert set(selected) == wanted, wanted - set(selected)
    cases = []
    for label, row in selected.items():
        uid = row['objetivo_uid']; j = by_uid[uid]
        i = (evaluar.date.fromisoformat(row['fecha'])-evaluar.date(2024,1,1)).days*24 + int(row['hora'])
        target = stations[j]['codigo']
        donor_codes = [c for c in codes if c != target]
        available = [c for c in donor_codes if math.isfinite(values[i, by_code[c]])]
        ranking, picked, status, margin, area, _ = evaluar.geo.select_case(target, available, xy, 5, rules)
        trace = json.loads(row['donantes_json'])
        assert [x['uid'] for x in trace] == [stations[by_code[c]]['uid'] for _, c in picked]
        assert all(x['uid'] != uid for x in trace)
        assert row['clase_geometrica'] == status
        assert int(row['n_disponibles']) == len(ranking)
        assert row['referencia_estado'] == states[i,j]
        emit = status == 'interior'
        assert (row['emision'] == '1') == emit
        if emit:
            assert len(picked) == 5
            weights = evaluar.pesos_idw(picked, 2, rules['distancia_cero_m'])
            nearest = evaluar.vecino(picked, rules['tolerancia_empate_m'], rules['distancia_cero_m'])
            nn = float(values[i, by_code[nearest]])
            idw = math.fsum(weights[c]*float(values[i, by_code[c]]) for _, c in picked)
            assert math.isclose(float(row['pred_nn_ppm']), nn, abs_tol=1e-15)
            assert math.isclose(float(row['pred_idw_p2_ppm']), idw, abs_tol=1e-15)
            if states[i,j] == 'numerico':
                obs = float(values[i,j])
                assert math.isclose(float(row['error_nn_ppm']), nn-obs, abs_tol=1e-15)
                assert math.isclose(float(row['error_idw_p2_ppm']), idw-obs, abs_tol=1e-15)
            else:
                assert row['error_nn_ppm'] == row['error_idw_p2_ppm'] == ''
        else:
            assert row['pred_nn_ppm'] == row['pred_idw_p2_ppm'] == ''
        cases.append({'tipo': label, 'uid': uid, 'fecha': row['fecha'], 'hora': int(row['hora']),
                      'estado': row['referencia_estado'], 'clase_geometrica': status,
                      'emision': emit, 'evaluable': row['evaluable'] == '1'})
    (HERE / 'verificacion_casos.json').write_text(json.dumps(cases, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('casos recalculados', len(cases), sorted(selected))


if __name__ == '__main__': main()

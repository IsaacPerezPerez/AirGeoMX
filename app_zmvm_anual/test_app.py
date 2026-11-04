"""Contrastes puntuales contra predicciones anuales conservadas y casos límite."""
import csv
import json
from pathlib import Path
import unittest

from data import AnnualData

ROOT = Path(__file__).resolve().parent.parent


def saved(month, code, day, hour):
    path = ROOT / f'evaluacion_anual_o3_2023_v1/bloques/2023-{month:02d}/predicciones.csv'
    with path.open(encoding='utf-8-sig', newline='') as f:
        return next(r for r in csv.DictReader(f) if r['objetivo_codigo'] == code and r['fecha'] == day and int(r['hora']) == hour)


class AnnualAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = AnnualData()

    def test_network_and_dates(self):
        self.assertEqual(len(self.data.stations), 32)
        self.assertEqual(len(self.data.municipalities), 84)
        self.assertTrue(self.data.by_code['INN'])
        for day in ('2023-01-01', '2023-07-14', '2023-12-31'):
            self.assertEqual(len(self.data.values_at(day, 0)), 32)
        with self.assertRaises(ValueError):
            self.data.values_at('2024-01-01', 0)

    def test_saved_predictions_across_months_and_zones(self):
        for month, code, day, hour in [(1,'MER','2023-01-01',0), (4,'AJM','2023-04-01',0),
                                       (7,'XAL','2023-07-01',0), (10,'TAH','2023-10-01',3),
                                       (12,'CAM','2023-12-01',0), (1,'ACO','2023-01-01',0),
                                       (1,'AJM','2023-01-30',8)]:
            with self.subTest(code=code, day=day, hour=hour):
                expected = saved(month, code, day, hour)
                actual = self.data.estimate(day, hour, 'evaluacion', target=code)
                result = actual['result']
                self.assertEqual(result['state'], expected['clase_geometrica'])
                self.assertEqual(result['emit'], expected['emision'] == '1')
                self.assertEqual([d['uid'] for d in result['selected']], expected['seleccionados_uid'].split(';') if expected['seleccionados_uid'] else [])
                self.assertEqual([self.data.by_code[c]['uid'] for c in result['available_ranked']], expected['disponibles_ordenados_uid'].split(';') if expected['disponibles_ordenados_uid'] else [])
                self.assertNotIn(code, result['available_ranked'])
                for donor, trace in zip(result['selected'], json.loads(expected['donantes_json'])):
                    self.assertAlmostEqual(donor['distance_m'], trace['distancia_m'], places=8)
                    self.assertEqual(donor['value_ppm'], trace['valor_ppm'])
                    self.assertEqual(donor['weight_idw'], trace['peso_idw_p2'])
                    self.assertEqual(donor['weight_nn'], trace['peso_nn'])
                for key, column in [('nn_ppm','pred_nn_ppm'), ('idw_ppm','pred_idw_p2_ppm')]:
                    self.assertAlmostEqual(result[key], float(expected[column]), places=14) if expected[column] else self.assertIsNone(result[key])
                self.assertEqual(actual['reference'], float(expected['observacion_ppm']) if expected['observacion_ppm'] else None)
                if expected['emision_sin_referencia'] == '1':
                    self.assertIsNone(actual['errors']['NN'])
                    self.assertIsNone(actual['errors']['IDW'])

    def test_no_reference_leak(self):
        original = self.data.values_at
        base = original('2023-01-01', 0)
        before = self.data.estimate('2023-01-01', 0, 'evaluacion', target='MER')
        try:
            self.data.values_at = lambda day, hour: {**base, 'MER': 0.999999}
            after = self.data.estimate('2023-01-01', 0, 'evaluacion', target='MER')
        finally:
            self.data.values_at = original
        self.assertEqual(before['result'], after['result'])
        self.assertNotEqual(before['reference'], after['reference'])

    def test_zero_distance_exterior_and_abstention(self):
        mer = self.data.coords['MER']
        point = self.data.estimate('2023-01-01', 0, 'consulta', lat=mer['latitud'], lon=mer['longitud'])
        self.assertEqual(point['result']['selected'][0]['distance_m'], 0.0)
        self.assertIn(point['result']['state'], ('borde', 'interior'))
        outside = self.data.estimate('2023-01-01', 0, 'consulta', lat=0, lon=0)
        self.assertEqual(outside['territory'], 'fuera_de_ZMVM')
        self.assertIsNone(outside['result'])
        abstain = self.data.estimate('2023-01-01', 0, 'evaluacion', target='ACO')
        self.assertIsNotNone(abstain['reference'])
        self.assertFalse(abstain['result']['emit'])
        self.assertEqual(self.data.values_at('2023-01-01', 23)['TLA'], 0.0)
        scarce = self.data.estimate('2023-01-22', 0, 'evaluacion', target='ACO')
        self.assertEqual(scarce['result']['state'], 'donantes_disponibles_menor_k')
        self.assertFalse(scarce['result']['emit'])
        external = self.data.estimate('2023-01-01', 0, 'evaluacion', target='INN')
        self.assertEqual(external['territory'], 'externa_objetivo')
        self.assertNotIn('INN', external['result']['available_ranked'])

    def test_saved_support_months_annual_and_hour(self):
        annual = self.data.support_data('2023')
        january = self.data.support_data('2023-01')
        february = self.data.support_data('2023-02')
        july = self.data.support_data('2023-07')
        self.assertEqual((annual['grid_points'], annual['stations'], annual['hours']), (2321, 32, 8760))
        self.assertEqual((january['hours'], february['hours']), (744, 672))
        self.assertEqual(sum(p['support_hours'] for p in annual['points']), 4405884)
        self.assertEqual(sum(p['support_hours'] for p in january['points']), 411722)
        with (ROOT / 'diagnostico_red_anual_2023/soporte_punto_mes.csv').open(encoding='utf-8-sig', newline='') as f:
            saved_rows = {(r['mes'], r['id_punto']): r for r in csv.DictReader(f) if r['mes'] in ('2023-01', '2023-07')}
        for period, result in [('2023-01', january), ('2023-07', july)]:
            for point in result['points']:
                saved_row = saved_rows[(period, point['id'])]
                self.assertEqual(point['support_hours'], int(saved_row['principal_soporte_horas']))
                self.assertAlmostEqual(point['support_pct'], float(saved_row['principal_soporte_pct']), places=10)
        self.assertTrue(any(p['support_hours'] == 0 for p in annual['points']))
        point = next(p for p in annual['points'] if p['id'] == 'P00010')
        self.assertGreater(point['support_pct'], 90)
        current = self.data.estimate('2023-01-22', 0, 'consulta', lat=point['lat'], lon=point['lon'])
        self.assertFalse(current['result']['emit'])
        with self.assertRaises(ValueError):
            self.data.support_data('2024-01')


if __name__ == '__main__':
    unittest.main()

"""Casos de la muestra ficticia sin bases ni cartografía externas al clon."""
import gzip
import json
from pathlib import Path
import unittest

from data import AnnualData


class DemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = AnnualData(demo=True)

    def test_labels_and_missing_zero(self):
        self.assertEqual(self.data.labels, [('2023-07-15', hour) for hour in (10, 11, 12)])
        values = self.data.values_at('2023-07-15', 11)
        self.assertEqual(len(values), 32)
        self.assertIsNone(values['MER'])
        self.assertEqual(values['TLA'], 0.0)
        with self.assertRaises(ValueError):
            self.data.values_at('2023-07-15', 9)

    def test_interior_and_exterior(self):
        inside = self.data.estimate('2023-07-15', 10, 'consulta', lat=19.4, lon=-99.12)
        self.assertEqual(inside['result']['state'], 'interior')
        self.assertTrue(inside['result']['emit'])
        self.assertEqual(inside['point']['municipalities'], [{'id': '09006', 'name': 'Iztacalco'}])
        outside = self.data.estimate('2023-07-15', 10, 'consulta', lat=19.9, lon=-100)
        self.assertEqual(outside['result']['state'], 'exterior')
        self.assertFalse(outside['result']['emit'])
        self.assertEqual(outside['territory'], 'contexto_geoestadistico')

    def test_held_out_target_cannot_donate(self):
        result = self.data.estimate('2023-07-15', 10, 'evaluacion', target='MER')
        self.assertTrue(result['result']['emit'])
        self.assertNotIn('MER', result['result']['available_ranked'])
        self.assertNotIn('MER', [d['code'] for d in result['result']['selected']])
        original = self.data.values_at
        try:
            self.data.values_at = lambda day, hour: {**original(day, hour), 'MER': 999.0}
            changed = self.data.estimate('2023-07-15', 10, 'evaluacion', target='MER')
        finally:
            self.data.values_at = original
        self.assertEqual(result['result'], changed['result'])
        self.assertNotEqual(result['reference'], changed['reference'])
        self.assertIsNone(self.data.estimate('2023-07-15', 11, 'evaluacion', target='MER')['reference'])

    def test_scarce_donors_and_geographic_context(self):
        result = self.data.estimate('2023-07-15', 12, 'consulta', lat=19.4, lon=-99.12)
        self.assertEqual(result['result']['state'], 'donantes_disponibles_menor_k')
        self.assertFalse(result['result']['emit'])
        self.assertEqual(len(self.data.map_data()['municipalities']), 84)
        self.assertTrue(self.data.info_data()['demo'])
        path = Path(__file__).resolve().parent / 'demo/municipios_84_inegi_2025.geojson.gz'
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            cartography = json.load(stream)
        self.assertIn('INEGI', cartography['metadatos']['cartografia'])
        self.assertEqual(len(cartography['features']), 84)
        self.assertEqual(cartography['derivacion']['original_sha256'],
                         '41dcb1108ddf59df49e8ef21e2d03bf3fc5b20a108bb76f8842317f607bca728')


if __name__ == '__main__':
    unittest.main()

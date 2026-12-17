"""Contrastes puntuales contra predicciones anuales conservadas y casos límite."""
import csv
import json
from html.parser import HTMLParser
from pathlib import Path
import unittest

from data import AnnualData

ROOT = Path(__file__).resolve().parent.parent


class _MarkupTree(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.elements = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        element_id = attrs.get('id')
        parent_tag = self.stack[-1][0] if self.stack else None
        ancestors = [item[1] for item in self.stack if item[1]]
        if element_id:
            self.elements[element_id] = {'tag': tag, 'parent_tag': parent_tag, 'ancestors': ancestors}
        if tag not in self.VOID:
            self.stack.append((tag, element_id))

    def handle_startendtag(self, tag, attrs):
        attrs = dict(attrs)
        element_id = attrs.get('id')
        if element_id:
            self.elements[element_id] = {
                'tag': tag,
                'parent_tag': self.stack[-1][0] if self.stack else None,
                'ancestors': [item[1] for item in self.stack if item[1]],
            }

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break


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

    def test_primary_views_are_siblings_and_particles_remain_in_analysis(self):
        html = (Path(__file__).resolve().parent / 'static' / 'index.html').read_text(encoding='utf-8')
        parser = _MarkupTree()
        parser.feed(html)
        main_views = ('explorer-section', 'analysis-view', 'metrics-section', 'support-section')
        for section_id in main_views:
            with self.subTest(section=section_id):
                self.assertIn(section_id, parser.elements)
                element = parser.elements[section_id]
                self.assertEqual(element['parent_tag'], 'main')
                self.assertFalse(set(main_views) - {section_id} & set(element['ancestors']))
                self.assertIn(f'tab-{section_id.removesuffix("-section").replace("-view", "")}', parser.elements)
        self.assertIn('analysis-view', parser.elements['particles-section']['ancestors'])
        for section_id in ('metrics-section', 'support-section'):
            self.assertNotIn('analysis-view', parser.elements[section_id]['ancestors'])
        required_controls = (
            'tab-explorer', 'tab-analysis', 'tab-metrics', 'tab-support',
            'explorer-pollutant', 'explorer-date', 'explorer-hour', 'explorer-station', 'explorer-municipality',
            'geo-display-mode', 'study-highlights', 'annual-availability-pollutant',
            'annual-availability-period', 'annual-availability-table',
            'run-analysis', 'run-estimate', 'support-period', 'support-find', 'support-consult',
            'external-global-table', 'external-month-table', 'support-map', 'scatter-chart', 'rama-chart',
        )
        for control_id in required_controls:
            with self.subTest(control=control_id):
                self.assertIn(control_id, parser.elements)
        js = (Path(__file__).resolve().parent / 'static' / 'app.js').read_text(encoding='utf-8')
        for target in main_views:
            self.assertIn(f"'{target}'", js)
        self.assertIn("if(name==='metrics'){loadEvaluation();loadParticleEvaluation();}", js)
        self.assertIn("if(name==='support'){supportResize();loadSupport();loadRamaAvailability();}", js)
        self.assertIn("$('tab-explorer').onclick=()=>showTab('explorer')", js)
        self.assertIn("$('tab-analysis').onclick=()=>showTab('analysis')", js)
        self.assertIn("['explorer-pollutant','explorer-date','explorer-hour']", js)
        self.assertIn("$(id).onchange=loadGeoMap", js)
        self.assertIn("$('explorer-station').onchange=renderGeoMap", js)
        self.assertIn("$('explorer-municipality').onchange=renderGeoMap", js)
        self.assertIn("$('geo-display-mode').onchange=renderGeoMap", js)
        self.assertIn("/api/rama/availability?", js)
        self.assertIn("function populateSupportPeriods()", js)
        self.assertIn("Año 2023','year'", js)
        self.assertIn("function populateLegacySupportPeriods(meta)", js)
        self.assertIn("SINAICA del 1–7 de julio de 2023", html)
        self.assertIn("$('tab-metrics').onclick=()=>showTab('metrics')", js)
        self.assertIn("$('tab-support').onclick=()=>showTab('support')", js)
        self.assertIn("$('run-analysis').onclick=runRamaAnalysis", js)
        self.assertIn("$('run-estimate').onclick=runParticleEstimate", js)
        self.assertIn("$('support-period').onchange=loadSupport", js)
        self.assertIn("$('support-find').onclick", js)
        self.assertIn("$('support-consult').onclick", js)
        self.assertIn("window.addEventListener('resize'", js)
        self.assertIn('drawRamaChart();drawScatterChart();', js)

    def test_removed_redundant_copy_stays_out_of_explorer(self):
        html = (Path(__file__).resolve().parent / "static" / "index.html").read_text(encoding="utf-8")
        for phrase in (
            "Explora observaciones RAMA 2023, estaciones con ubicación respaldada",
            "Mediciones observadas y estimaciones experimentales en estaciones con ubicación respaldada",
            "Índice AIRE Y SALUD: no evaluable.",
            "AirGeoMX · consulta local. RAMA 2023 y las bases previas se conservan",
            "Atención:",
        ):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, html)

    def test_explorer_uses_fixed_level_metadata_and_hides_redundant_model_panel(self):
        root = Path(__file__).resolve().parent
        html = (root / "static" / "index.html").read_text(encoding="utf-8")
        js = (root / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("geo-model-detail", html + js)
        self.assertIn("concentrationLevel", js)
        self.assertIn("observed_level", js)
        self.assertIn("estimate_level", js)
        self.assertIn("NOM-172-SEMARNAT-2019", html)
        config = json.loads((root / "config" / "niveles_concentracion_rama_2023.json").read_text(encoding="utf-8"))
        self.assertEqual(set(config["levels"]), {"O3", "CO", "NO2", "SO2", "PM2.5", "PM10"})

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

"""Consulta horaria de la red anual fijada y del estimador comprobado."""
import csv
import calendar
from contextlib import closing
from datetime import date
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OLD = ROOT / 'AirGeoMX_Multisitio_Local_Ejecucion_v1'
sys.path.insert(0, str(OLD))
from modelos import estimar  # noqa: E402
from protocolo import reproducir_geometria as geo  # noqa: E402

# Geometría territorial idéntica a la aplicación local anterior.
from importlib.util import spec_from_file_location, module_from_spec
_spec = spec_from_file_location('territorio_zmvm', ROOT / 'app_zmvm/data.py')
_territorio = module_from_spec(_spec)
_spec.loader.exec_module(_territorio)
_polygon_covers = _territorio._polygon_covers


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class AnnualData:
    def __init__(self, demo=False):
        self.demo = demo
        self.config = json.loads((ROOT / 'evaluacion_anual_o3_2023_v1/configuracion_fijada.json').read_text(encoding='utf-8'))
        for entry in self.config['codigo'].values():
            path = ROOT / entry['ruta']
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                raise ValueError('Cambió el código fijado: ' + entry['ruta'])
        self.rules = json.loads((OLD / 'protocolo/reglas_comparacion_v1.json').read_text(encoding='utf-8'))
        if hashlib.sha256((OLD / 'protocolo/reglas_comparacion_v1.json').read_bytes()).hexdigest() != self.config['reglas_sha256']:
            raise ValueError('Cambió la regla fijada')
        network = json.loads((ROOT / 'diagnostico_red_anual_2023/configuracion_red.json').read_text(encoding='utf-8'))
        self.stations = self.config['estaciones']
        if [s['uid'] for s in self.stations] != network['principal'] or len(self.stations) != 32:
            raise ValueError('Red anual principal alterada')
        self.by_code = {s['codigo']: s for s in self.stations}
        self.by_uid = {s['uid']: s for s in self.stations}
        decisions = {r['estacion_uid']: r for r in read_csv(ROOT / 'diagnostico_red_anual_2023/decisiones_estaciones.csv')}
        if any(decisions[s['uid']]['decision'] != 'principal' or
               any(s[field] != decisions[s['uid']][column] for field, column in
                   (('codigo', 'codigo'), ('red', 'red'), ('fuente', 'fuente_anual'),
                    ('latitud_ficha', 'latitud_ficha'), ('longitud_ficha', 'longitud_ficha')))
               for s in self.stations):
            raise ValueError('Identidad o coordenadas de la red principal alteradas')
        self.coords = {s['codigo']: {'latitud': float(s['latitud_ficha']), 'longitud': float(s['longitud_ficha'])} for s in self.stations}
        self.xy = geo.project(self.coords, self.rules['proyeccion'])
        self.municipalities = []
        if demo:
            with gzip.open(HERE / 'demo/municipios_84_inegi_2025.geojson.gz', 'rt', encoding='utf-8') as stream:
                features = json.load(stream)['features']
        else:
            features = json.loads((ROOT / 'ZMVM_84_INEGI_2025.geojson').read_text(encoding='utf-8'))['features']
        if len(features) != 84:
            raise ValueError('Demarcaciones incompletas')
        for feature in features:
            geom = feature['geometry']
            polygons = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
            points = [p for poly in polygons for ring in poly for p in ring]
            west, south, east, north = (min(p[0] for p in points), min(p[1] for p in points),
                                        max(p[0] for p in points), max(p[1] for p in points))
            label = next(((lon, lat) for fx, fy in ((.5,.5),(.25,.5),(.75,.5),(.5,.25),(.5,.75),(.25,.25),(.75,.75))
                          for lon, lat in ((west + fx * (east - west), south + fy * (north - south)),)
                          if any(_polygon_covers(lon, lat, poly) for poly in polygons)), None)
            self.municipalities.append({'id': feature['properties']['cvegeo'], 'name': feature['properties']['nomgeo'],
                'polygons': polygons, 'bbox': (west, south, east, north), 'label': label})
        self.station_map = []
        for s in self.stations:
            c = self.coords[s['codigo']]
            self.station_map.append({'uid': s['uid'], 'code': s['codigo'], 'name': decisions[s['uid']]['nombre'],
                'network': s['red'], 'source': s['fuente'], 'lat': c['latitud'], 'lon': c['longitud'],
                'external': not bool(self.municipality(c['latitud'], c['longitud']))})
        if demo:
            self.demo_values = {}
            rows = read_csv(HERE / 'demo/synthetic_o3_2023.csv')
            for row in rows:
                key = (row['fecha'], int(row['hora']))
                if row['uid'] not in self.by_uid or row['valor_ppm'] == '':
                    value = None
                else:
                    value = float(row['valor_ppm'])
                    if not math.isfinite(value) or value < 0:
                        raise ValueError('Valor sintético inválido')
                if row['uid'] not in self.by_uid or row['uid'] in self.demo_values.setdefault(key, {}):
                    raise ValueError('UID sintético duplicado o desconocido')
                self.demo_values[key][row['uid']] = value
            if not self.demo_values or any(len(v) != 32 for v in self.demo_values.values()):
                raise ValueError('Muestra sintética incompleta')
            self.labels = sorted(self.demo_values)
            return
        index = HERE / 'mediciones_2023.sqlite'
        if not index.exists():
            raise FileNotFoundError('Falta el índice local. Ejecute preparar_indice.py una vez.')
        with closing(sqlite3.connect(f'file:{index.as_posix()}?mode=ro', uri=True)) as db:
            signature = db.execute("SELECT valor FROM metadata WHERE clave='configuracion_sha256'").fetchone()
            base_hash = db.execute("SELECT valor FROM metadata WHERE clave='base_sha256'").fetchone()
            count = db.execute('SELECT COUNT(*) FROM mediciones').fetchone()[0]
        if signature != (self.config['firma_sha256'],) or base_hash != (self.config['sha256_insumos']['base'],) or count != 32 * 8760:
            raise ValueError('Índice local incompatible o incompleto')
        results = ROOT / 'evaluacion_anual_o3_2023_v1/resultados'
        self.metrics = {p: read_csv(results / f'metricas_{p}.csv') for p in ('mensual', 'anual', 'periodos')}
        self.coverage = {p: read_csv(results / f'cobertura_{p}.csv') for p in ('mensual', 'anual', 'periodos')}
        self.summary = json.loads((results / 'resumen.json').read_text(encoding='utf-8'))
        self.support = self._load_support(network)

    def _load_support(self, network):
        """Valida la tabla conservada y suma el año sin recalcular geometría."""
        grid_path = ROOT / 'AirGeoMX_Viabilidad_Anual_2023_v1/resultados/malla_2km.csv'
        if hashlib.sha256(grid_path.read_bytes()).hexdigest() != network['malla_sha256']:
            raise ValueError('Cambió la malla del diagnóstico anual')
        if (network['reglas_sha256'] != self.config['reglas_sha256'] or
                network['k'] != self.config['k'] or network['radio_maximo_m'] is not None):
            raise ValueError('Geometría incompatible con el diagnóstico anual')
        grid = read_csv(grid_path)
        if len(grid) != 2321 or len({p['id_punto'] for p in grid}) != 2321:
            raise ValueError('Malla anual incompleta')
        by_id = {p['id_punto']: p for p in grid}
        rows = read_csv(ROOT / 'diagnostico_red_anual_2023/soporte_punto_mes.csv')
        months = {f'2023-{month:02d}': {} for month in range(1, 13)}
        for row in rows:
            month, point_id = row['mes'], row['id_punto']
            if month not in months or point_id not in by_id or point_id in months[month]:
                raise ValueError('Filas de soporte duplicadas o desconocidas')
            point = by_id[point_id]
            if any(row[key] != point[key] for key in ('cvegeo', 'municipio', 'longitud', 'latitud')):
                raise ValueError('La geometría del soporte difiere de la malla')
            hours = calendar.monthrange(2023, int(month[-2:]))[1] * 24
            support = int(row['principal_soporte_horas'])
            states = [int(row[f'principal_{key}']) for key in ('falta_5', 'borde', 'degenerada', 'exterior')]
            if int(row['horas']) != hours or support + sum(states) != hours or not 0 <= support <= hours:
                raise ValueError('Denominador o estados de soporte incompatibles')
            if not math.isclose(float(row['principal_soporte_pct']), 100 * support / hours, abs_tol=1e-9):
                raise ValueError('Porcentaje mensual de soporte incompatible')
            months[month][point_id] = support
        if len(rows) != 2321 * 12 or any(len(points) != 2321 for points in months.values()):
            raise ValueError('Faltan puntos o meses en el soporte anual')
        total = sum(sum(points.values()) for points in months.values())
        diagnostic = json.loads((ROOT / 'diagnostico_red_anual_2023/resumen.json').read_text(encoding='utf-8'))
        if total != diagnostic['principal']['soporte'] or diagnostic['principal']['estaciones'] != 32:
            raise ValueError('El total de soporte difiere del diagnóstico conservado')
        annual = {point_id: sum(month[point_id] for month in months.values()) for point_id in by_id}
        return {'grid': grid, 'months': months, 'annual': annual}

    def support_data(self, period):
        if period == '2023':
            counts, hours = self.support['annual'], 8760
        elif period in self.support['months']:
            counts = self.support['months'][period]
            hours = calendar.monthrange(2023, int(period[-2:]))[1] * 24
        else:
            raise ValueError('Periodo de soporte inválido')
        return {'period': period, 'hours': hours, 'network': 'principal', 'stations': 32,
                'grid_points': 2321, 'points': [
                    {'id': row['id_punto'], 'municipality': row['municipio'], 'cvegeo': row['cvegeo'],
                     'lat': float(row['latitud']), 'lon': float(row['longitud']),
                     'support_hours': counts[row['id_punto']], 'support_pct': 100 * counts[row['id_punto']] / hours}
                    for row in self.support['grid']]}

    def municipality(self, lat, lon):
        matches = []
        for m in self.municipalities:
            west, south, east, north = m['bbox']
            if west <= lon <= east and south <= lat <= north and any(_polygon_covers(lon, lat, poly) for poly in m['polygons']):
                matches.append({'id': m['id'], 'name': m['name']})
        return sorted(matches, key=lambda m: m['id'])

    def map_data(self):
        return {'municipalities': self.municipalities, 'stations': self.station_map}

    def info_data(self):
        return {'demo': self.demo, 'labels': [{'date': d, 'hour': h} for d, h in self.labels] if self.demo else None,
                'data_type': 'sintéticos; no son mediciones' if self.demo else 'mediciones anuales verificadas'}

    def values_at(self, day, hour):
        try:
            d = date.fromisoformat(day)
        except (TypeError, ValueError):
            raise ValueError('Fecha inválida')
        if d.year != 2023 or type(hour) is not int or not 0 <= hour < 24:
            raise ValueError('Seleccione una etiqueta publicada de 2023')
        if self.demo:
            if (day, hour) not in self.demo_values:
                raise ValueError('Etiqueta no incluida en la muestra sintética')
            values = self.demo_values[(day, hour)]
            return {s['codigo']: values[s['uid']] for s in self.stations}
        with closing(sqlite3.connect(f'file:{(HERE / "mediciones_2023.sqlite").as_posix()}?mode=ro', uri=True)) as db:
            rows = db.execute('SELECT uid, valor FROM mediciones WHERE fecha=? AND hora=?', (day, hour)).fetchall()
        if len(rows) != 32:
            raise ValueError('Etiqueta incompleta en el índice')
        values = {self.by_uid[uid]['codigo']: value for uid, value in rows}
        return {s['codigo']: values[s['codigo']] for s in self.stations}

    def estimate(self, day, hour, mode, lat=None, lon=None, target=None):
        values = self.values_at(day, hour)
        available = sum(v is not None for v in values.values())
        if mode == 'consulta':
            if lat is None or lon is None or not all(math.isfinite(v) for v in (lat, lon)) or abs(lat) > 90 or abs(lon) > 180:
                raise ValueError('Coordenadas válidas obligatorias')
            point = {'lat': lat, 'lon': lon, 'municipalities': self.municipality(lat, lon)}
            if not self.demo and not point['municipalities']:
                return {'mode': mode, 'point': point, 'territory': 'fuera_de_ZMVM', 'available_count': available,
                    'measurements': values, 'result': None, 'reference': None, 'errors': None}
            code = '__PUNTO__'
            projection = self.rules['proyeccion']
            xy = dict(self.xy)
            xy[code] = (projection['radio_m'] * math.cos(math.radians(projection['origen_lat'])) *
                math.radians(lon - projection['origen_lon']), projection['radio_m'] * math.radians(lat - projection['origen_lat']))
            donors = values
            reference = None
        elif mode == 'evaluacion':
            if target not in self.by_code:
                raise ValueError('Estación objetivo inválida')
            code = target
            c = self.coords[code]
            point = {'lat': c['latitud'], 'lon': c['longitud'], 'municipalities': self.municipality(c['latitud'], c['longitud'])}
            xy = self.xy
            donors = {c: v for c, v in values.items() if c != target}
            reference = values[target]  # nunca se pasa al estimador
        else:
            raise ValueError('Modo inválido')
        result = estimar(code, donors, xy, self.rules)
        selected = [{'uid': self.by_code[c]['uid'], 'code': c, 'distance_m': d, 'value_ppm': donors[c],
            'weight_idw': result['pesos_IDW'][c] if result['emitir'] else None,
            'weight_nn': result['pesos_NN'][c] if result['emitir'] else None} for d, c in result['elegidos']]
        public = {'state': result['clase'], 'emit': result['emitir'], 'margin_m': result['margen_m'], 'area_m2': result['area_m2'],
            'available_ranked': [c for _, c in result['ranking']], 'selected': selected,
            'hull': result['poligono'], 'neighbor': result['vecino'],
            'nn_ppm': result['estimacion_NN'], 'idw_ppm': result['estimacion_IDW']}
        return {'mode': mode, 'point': point, 'territory': 'contexto_geoestadistico' if self.demo else ('ZMVM' if point['municipalities'] else 'externa_objetivo'),
            'target': target if mode == 'evaluacion' else None, 'available_count': available,
            'measurements': values, 'result': public, 'reference': reference,
            'errors': {'NN': public['nn_ppm'] - reference if public['emit'] and reference is not None else None,
                       'IDW': public['idw_ppm'] - reference if public['emit'] and reference is not None else None}}

    def metrics_data(self):
        return {'metrics': self.metrics, 'coverage': self.coverage, 'summary': self.summary,
                'stations': [{'uid': s['uid'], 'code': s['codigo']} for s in self.stations]}

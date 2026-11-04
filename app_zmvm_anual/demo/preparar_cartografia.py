"""Deriva la cartografía ligera desde el GeoJSON original aportado localmente.

Uso: python app_zmvm_anual/demo/preparar_cartografia.py RUTA_AL_ORIGINAL
La demo sólo lee el resultado versionado; no necesita ejecutar este script.
"""
import gzip
import hashlib
import json
from pathlib import Path
import sys

SOURCE_SHA256 = '41dcb1108ddf59df49e8ef21e2d03bf3fc5b20a108bb76f8842317f607bca728'
OUTPUT = Path(__file__).resolve().parent / 'municipios_84_inegi_2025.geojson.gz'


def build(source):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError('El original no coincide con el SHA-256 documentado')
    original = json.loads(raw)
    features = original['features']
    if len(features) != 84 or len({f['properties']['cvegeo'] for f in features}) != 84:
        raise ValueError('La selección original no contiene 84 claves únicas')
    result = {
        'type': original['type'],
        'metadatos': original['metadatos'],
        'derivacion': {
            'fuente': 'INEGI, Marco Geoestadístico, diciembre de 2025',
            'seleccion': '84 demarcaciones de la ZMVM nominal según DOF 25-08-2026',
            'original_sha256': SOURCE_SHA256,
            'transformacion': 'Se retienen cvegeo, cve_ent y nomgeo; geometrías y vértices idénticos al original. JSON compacto y gzip.'
        },
        'features': [
            {'type': f['type'],
             'properties': {key: f['properties'][key] for key in ('cvegeo', 'cve_ent', 'nomgeo')},
             'geometry': f['geometry']}
            for f in features
        ],
    }
    encoded = json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    OUTPUT.write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
    return len(raw), len(OUTPUT.read_bytes())


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Uso: python preparar_cartografia.py RUTA_AL_ORIGINAL')
    original_size, output_size = build(Path(sys.argv[1]))
    print(f'GeoJSON original: {original_size} bytes; derivado gzip: {output_size} bytes')

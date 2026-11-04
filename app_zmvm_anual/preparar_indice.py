"""Índice local compacto de las 32 series verificadas; ejecución única, sin red."""
import csv
import hashlib
import json
import os
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONFIG = ROOT / 'evaluacion_anual_o3_2023_v1/configuracion_fijada.json'
BASE = ROOT / 'base_anual_2023/base_o3_2023.csv'
INDEX = HERE / 'mediciones_2023.sqlite'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def build():
    cfg = json.loads(CONFIG.read_text(encoding='utf-8'))
    for key, rel in [('base', BASE),
                     ('decisiones', ROOT / 'diagnostico_red_anual_2023/decisiones_estaciones.csv'),
                     ('red', ROOT / 'diagnostico_red_anual_2023/configuracion_red.json'),
                     ('reglas', ROOT / 'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json')]:
        if sha(rel) != cfg['sha256_insumos'][key]:
            raise ValueError('Cambió el insumo fijado: ' + key)
    uids = {s['uid'] for s in cfg['estaciones']}
    if len(uids) != 32:
        raise ValueError('La red fijada no contiene 32 UID únicos')
    temp = INDEX.with_suffix('.sqlite.partial')
    if temp.exists():
        temp.unlink()
    db = sqlite3.connect(temp)
    try:
        db.execute('CREATE TABLE mediciones (fecha TEXT NOT NULL, hora INTEGER NOT NULL, uid TEXT NOT NULL, valor REAL, PRIMARY KEY(fecha,hora,uid)) WITHOUT ROWID')
        db.execute('CREATE TABLE metadata (clave TEXT PRIMARY KEY, valor TEXT NOT NULL)')
        batch = []
        count = 0
        with BASE.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                if row['estacion_uid'] not in uids:
                    continue
                value = float(row['concentracion_ppm']) if row['concentracion_ppm'] != '' else None
                batch.append((row['fecha_publicada'], int(row['hora_publicada']), row['estacion_uid'], value))
                count += 1
                if len(batch) >= 5000:
                    db.executemany('INSERT INTO mediciones VALUES (?,?,?,?)', batch)
                    batch.clear()
            db.executemany('INSERT INTO mediciones VALUES (?,?,?,?)', batch)
        if count != 32 * 8760 or db.execute('SELECT COUNT(*) FROM mediciones').fetchone()[0] != count:
            raise ValueError('Índice incompleto')
        db.execute('INSERT INTO metadata VALUES (?,?)', ('configuracion_sha256', cfg['firma_sha256']))
        db.execute('INSERT INTO metadata VALUES (?,?)', ('base_sha256', cfg['sha256_insumos']['base']))
        db.commit()
    except Exception:
        db.close()
        temp.unlink(missing_ok=True)
        raise
    db.close()
    os.replace(temp, INDEX)
    print(f'Índice local: {count} valores o nulos de 32 estaciones; {INDEX}', flush=True)


if __name__ == '__main__':
    build()

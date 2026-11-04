"""Regenera exclusivamente la muestra ficticia incluida en Git; no lee mediciones."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
stations = json.loads((ROOT / 'evaluacion_anual_o3_2023_v1/configuracion_fijada.json').read_text(encoding='utf-8'))['estaciones']
with (HERE / 'synthetic_o3_2023.csv').open('w', encoding='utf-8', newline='') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('fecha', 'hora', 'uid', 'valor_ppm'))
    for hour in (10, 11, 12):
        for i, station in enumerate(stations):
            value = f'{0.018 + ((i * 7 + hour * 3) % 19) * 0.001:.3f}'
            if hour == 11 and station['codigo'] in ('MER', 'CAM', 'HGM'):
                value = ''
            if hour == 11 and station['codigo'] == 'TLA':
                value = '0.000'
            if hour == 12 and i >= 4:
                value = ''
            writer.writerow(('2023-07-15', hour, station['uid'], value))

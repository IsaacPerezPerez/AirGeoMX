"""Copia insumos auditados a una carpeta nueva y reproduce salidas sin red."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'evaluacion_temporal_o3_2024_v1'
DEST = ROOT / 'reproduccion_limpia_temporal_o3_2024_v1'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def copy(rel, target):
    source = ROOT / rel
    dest = DEST / target
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
    assert sha(source) == sha(dest)


def run(name):
    result = subprocess.run([sys.executable, str(DEST / 'evaluacion_temporal_o3_2024_v1' / name)],
                            cwd=DEST, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f'{name}: {result.stderr[-3000:]}')
    return result.stdout[-1500:]


def main():
    if DEST.exists():
        raise FileExistsError(f'Carpeta limpia ya existe; no sobrescribir: {DEST}')
    DEST.mkdir()
    prep = ROOT / 'preparacion_temporal_o3_2024_v1'
    shutil.copytree(prep, DEST / prep.name)
    for path in (DEST / prep.name).rglob('__pycache__'):
        for child in path.iterdir(): child.unlink()
        path.rmdir()
    essentials = [
        'base_anual_2023/base_o3_2023.csv',
        'diagnostico_red_anual_2023/decisiones_estaciones.csv',
        'diagnostico_red_anual_2023/configuracion_red.json',
        'AirGeoMX_Multisitio_Local_Ejecucion_v1/modelos.py',
        'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reproducir_geometria.py',
        'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json',
        'evaluacion_anual_o3_2023_v1/evaluar.py',
        'AirGeoMX_Viabilidad_Anual_2023_v1/plan_bloques_2023.json',
        'viabilidad_loso_ambiental_2023_v1/mascaras_loso_32.json',
        'evaluacion_anual_o3_2023_v1/resultados/cobertura_anual.csv',
        'evaluacion_anual_o3_2023_v1/resultados/cobertura_mensual.csv',
        'evaluacion_anual_o3_2023_v1/resultados/metricas_anual.csv']
    for rel in essentials: copy(rel, rel)
    for month in range(1, 13):
        for name in ('predicciones.csv', 'manifiesto.json'):
            rel = f'evaluacion_anual_o3_2023_v1/bloques/2023-{month:02d}/{name}'
            copy(rel, rel)
    for name in ('adquirir.py', 'construir_base.py', 'verificar_base.py', 'evaluar.py',
                 'resumir.py', 'comparar_anos.py', 'verificar_casos.py',
                 'congelacion_preconsulta.json', 'configuracion_2023_congelada.json',
                 'plan_bloques_2024.json', 'configuracion_ejecucion.json',
                 'contexto_unidad_actual.js', 'contexto_unidad_actual.procedencia.json'):
        copy(f'evaluacion_temporal_o3_2024_v1/{name}', f'evaluacion_temporal_o3_2024_v1/{name}')
    for folder in ('originales_anuales', 'procedencia'):
        shutil.copytree(SOURCE / folder, DEST / SOURCE.name / folder)
    outputs = []
    for script in ('construir_base.py', 'verificar_base.py', 'evaluar.py', 'resumir.py',
                   'comparar_anos.py', 'verificar_casos.py'):
        print(script, run(script), flush=True)
    compare = ['base_o3_2024.csv', 'base_o3_2024.manifiesto.json',
               'disponibilidad_mensual.csv', 'cotejo_muestra.csv', 'verificacion_casos.json']
    compare += [f'bloques/2024-{month:02d}/{name}' for month in range(1,13)
                for name in ('predicciones.csv', 'manifiesto.json')]
    compare += [str(p.relative_to(SOURCE)).replace('\\','/') for p in (SOURCE / 'resultados').iterdir() if p.is_file()]
    for rel in compare:
        source = SOURCE / rel
        copied = DEST / SOURCE.name / rel
        if not copied.exists() or sha(source) != sha(copied):
            raise ValueError(f'Reproducción diferente: {rel}')
        outputs.append({'archivo': rel, 'sha256': sha(source)})
    result = {'estado': 'reproduccion_limpia_igualdad_sha256', 'python': sys.version,
              'archivos_con_igualdad': len(outputs), 'salidas': outputs}
    path = DEST / 'verificacion_reproduccion.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (SOURCE / 'verificacion_reproduccion.json').write_text(path.read_text(encoding='utf-8'), encoding='utf-8')
    print('reproduccion limpia verificada', len(outputs), flush=True)


if __name__ == '__main__': main()

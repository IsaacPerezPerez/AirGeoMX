"""Verifica el manifiesto previo y ejecuta evaluación, métricas y figuras."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
manifest=json.loads((HERE/"MANIFIESTO_PRE_ERRORES.json").read_text(encoding="utf-8"))
for name,record in manifest["archivos"].items():
    path=ROOT/name
    if not path.exists() or path.stat().st_size!=record["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest()!=record["sha256"]:
        raise ValueError(f"Código/configuración/insumo distinto del manifiesto previo: {name}")
print("57 hashes previos verificados",flush=True)
cmd=[str(HERE/"evaluar_ridge.exe"),str(HERE),"--evaluate"]
with (HERE/"ejecucion.txt").open("w",encoding="utf-8") as log:
    subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
subprocess.run([sys.executable,str(HERE/"resumir_resultados.py")],check=True)
plot_python=ROOT/"AirGeoMX_Ensayo01/.venv/Scripts/python.exe"
subprocess.run([str(plot_python),str(HERE/"figuras.py")],check=True)
print("Evaluación completa")

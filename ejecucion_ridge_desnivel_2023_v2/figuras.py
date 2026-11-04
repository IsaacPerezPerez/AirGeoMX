"""Figuras estáticas de métricas observadas, con exterior separado."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE/"figuras"
OUT.mkdir(exist_ok=True)

def rows(name):
    with (HERE/name).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))

colors={"NN":"#8293a2","IDW_p2":"#237d8a","Ridge":"#e07a3f"}
interior=rows("deterioros_interior_estacion.csv")
ordered=sorted(interior,key=lambda x:(x["zona"],x["objetivo"]))
fig,ax=plt.subplots(figsize=(10,9))
y=np.arange(len(ordered))
vals=[float(x["diferencia_Ridge_menos_IDW_ppm"]) if x["n"]!="0" else 0 for x in ordered]
barcolors=["#c65443" if v>0 else "#247f79" if v<0 else "#b8bdc3" for v in vals]
ax.barh(y,vals,color=barcolors,height=.72)
ax.axvline(0,color="black",linewidth=.8)
ax.set_yticks(y,[f'{x["objetivo"]} · {x["zona"]} (n={x["n"]})' for x in ordered],fontsize=8)
ax.invert_yaxis()
ax.set_xlabel("MAE Ridge − MAE IDW (ppm); positivo = deterioro")
ax.set_title("LOSO interior 2023 · diferencia por estación")
ax.grid(axis="x",alpha=.2)
fig.tight_layout();fig.savefig(OUT/"01_interior_diferencia_estacion.png",dpi=170);plt.close(fig)

monthly=rows("metricas_interior_mes.csv")
fig,ax=plt.subplots(figsize=(10,4.5))
months=[f"2023-{m:02d}" for m in range(1,13)]
for model in ("NN","IDW_p2","Ridge"):
    d={r["mes"]:r for r in monthly if r["modelo"]==model}
    ax.plot(months,[float(d[m]["MAE_ppm"]) if d[m]["MAE_ppm"] else np.nan for m in months],marker="o",label=model,color=colors[model])
ax.set_ylabel("MAE (ppm)");ax.set_title("LOSO interior 2023 · casos pareados por mes")
ax.tick_params(axis="x",rotation=45);ax.grid(alpha=.2);ax.legend()
fig.tight_layout();fig.savefig(OUT/"02_interior_mae_mes.png",dpi=170);plt.close(fig)

ext=rows("metricas_exterior_zona.csv")
fig,ax=plt.subplots(figsize=(9,4.7))
zones=["centro","norte","oriente","poniente","sur"]
x=np.arange(len(zones));w=.24
for offset,model in enumerate(("NN","IDW_p2","Ridge")):
    d={r["zona"]:r for r in ext if r["modelo"]==model}
    ax.bar(x+(offset-1)*w,[float(d[z]["MAE_ppm"]) if d[z]["MAE_ppm"] else 0 for z in zones],width=w,label=model,color=colors[model])
ax.set_xticks(x,zones);ax.set_ylabel("MAE (ppm)")
ax.set_title("Exterior experimental 2023 · separado del interior")
ax.grid(axis="y",alpha=.2);ax.legend()
fig.tight_layout();fig.savefig(OUT/"03_exterior_experimental_mae_zona.png",dpi=170);plt.close(fig)
print("Figuras: 3 PNG")

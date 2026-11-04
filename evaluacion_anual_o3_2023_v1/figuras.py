"""Figuras descriptivas de estaciones, sin interpolar errores al territorio."""
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE/'resultados'

def read(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def val(x):return float(x) if x else np.nan

def main():
    stations=json.loads((HERE/'configuracion_fijada.json').read_text(encoding='utf-8'))['estaciones']
    codes=[s['codigo'] for s in stations]
    lat=np.array([float(s['latitud_ficha']) for s in stations]);lon=np.array([float(s['longitud_ficha']) for s in stations])
    annual={(r['objetivo_uid'],r['modelo']):r for r in read('metricas_anual.csv')}
    coverage={r['objetivo_uid']:r for r in read('cobertura_anual.csv')}
    maps=[('NN MAE (ppm)',np.array([val(annual[s['uid'],'NN']['MAE_ppm']) for s in stations]),'viridis',None),
          ('IDW p=2 MAE (ppm)',np.array([val(annual[s['uid'],'IDW_p2']['MAE_ppm']) for s in stations]),'viridis',None),
          ('IDW − NN MAE (ppm)',np.array([val(annual[s['uid'],'IDW_p2']['MAE_ppm'])-val(annual[s['uid'],'NN']['MAE_ppm']) for s in stations]),'coolwarm',0),
          ('NN sesgo (ppm)',np.array([val(annual[s['uid'],'NN']['sesgo_ppm']) for s in stations]),'coolwarm',0),
          ('IDW p=2 sesgo (ppm)',np.array([val(annual[s['uid'],'IDW_p2']['sesgo_ppm']) for s in stations]),'coolwarm',0),
          ('Cobertura evaluable (%)',np.array([val(coverage[s['uid']]['cobertura_evaluable_pct']) for s in stations]),'viridis',None)]
    fig,axes=plt.subplots(2,3,figsize=(16,10),constrained_layout=True)
    for ax,(title,arr,cmap,center) in zip(axes.flat,maps):
        finite=np.isfinite(arr)
        if center is None:style={'vmin':0}
        else:
            extent=max(np.nanmax(abs(arr)),1e-9);style={'norm':TwoSlopeNorm(vmin=-extent,vcenter=0,vmax=extent)}
        sc=ax.scatter(lon[finite],lat[finite],c=arr[finite],s=95,cmap=cmap,edgecolors='black',linewidths=.4,**style)
        ax.scatter(lon[~finite],lat[~finite],marker='x',c='gray',s=80)
        for x,y,label in zip(lon,lat,codes):ax.annotate(label,(x,y),xytext=(4,4),textcoords='offset points',fontsize=7)
        fig.colorbar(sc,ax=ax,shrink=.75);ax.set_title(title);ax.set_xlabel('Longitud de ficha');ax.set_ylabel('Latitud de ficha')
        ax.grid(alpha=.2)
    fig.suptitle('O₃ 2023 · resultados por estación de la red principal (× = sin casos evaluables)')
    fig.savefig(OUT/'01_territorio_errores_sesgo_cobertura.png',dpi=150);plt.close(fig)

    monthly={(r['periodo'],r['objetivo_uid'],r['modelo']):r for r in read('metricas_mensual.csv')}
    cov_month={(r['periodo'],r['objetivo_uid']):r for r in read('cobertura_mensual.csv')}
    months=[f'2023-{m:02d}' for m in range(1,13)]
    arrays=[]
    for model,key in [('NN','MAE_ppm'),('IDW_p2','MAE_ppm'),('NN','sesgo_ppm'),('IDW_p2','sesgo_ppm')]:
        arrays.append(np.array([[val(monthly[mo,s['uid'],model][key]) for mo in months] for s in stations]))
    arrays.append(np.array([[val(cov_month[mo,s['uid']]['cobertura_evaluable_pct']) for mo in months] for s in stations]))
    arrays.append(arrays[1]-arrays[0])
    titles=['NN MAE (ppm)','IDW p=2 MAE (ppm)','NN sesgo (ppm)','IDW p=2 sesgo (ppm)',
            'Cobertura evaluable (%)','IDW − NN MAE (ppm)']
    fig,axes=plt.subplots(2,3,figsize=(17,16),constrained_layout=True)
    for ax,arr,title in zip(axes.flat,arrays,titles):
        signed='sesgo' in title or '−' in title
        limit=max(np.nanmax(abs(arr)),1e-9) if signed else None
        cmap=plt.get_cmap('coolwarm' if signed else 'viridis').copy();cmap.set_bad('#d8d8d8')
        im=ax.imshow(np.ma.masked_invalid(arr),aspect='auto',cmap=cmap,
                     norm=TwoSlopeNorm(vmin=-limit,vcenter=0,vmax=limit) if signed else None,
                     vmin=None if signed else 0)
        ax.set_title(title);ax.set_xticks(range(12),[str(m) for m in range(1,13)])
        ax.set_yticks(range(32),codes,fontsize=8);ax.set_xlabel('Mes 2023')
        fig.colorbar(im,ax=ax,shrink=.7)
        if title!='Cobertura evaluable (%)':
            for j,s in enumerate(stations):
                for m,mo in enumerate(months):
                    n=int(monthly[mo,s['uid'],'NN']['n'])
                    if 0<n<30:ax.text(m,j,'•',ha='center',va='center',color='white',fontsize=9)
    fig.suptitle('O₃ 2023 · gris = n 0, punto = 1≤n<30; meses y estaciones con igual escala por panel')
    fig.savefig(OUT/'02_meses_errores_sesgo_cobertura.png',dpi=140);plt.close(fig)
    print('Figuras guardadas',flush=True)

if __name__=='__main__':main()

from pathlib import Path
import hashlib, itertools, json, math, zipfile
import numpy as np, pandas as pd
from scipy.spatial import Delaunay, QhullError
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor

ROOT=Path(__file__).resolve().parents[1]; OUT=Path(__file__).resolve().parent
EXP=ROOT/'desarrollo_modelo_particulas_2022_2023_2026-12-10'
DATA22=EXP/'datos/rama_2022_desarrollo.csv'; DATA23=EXP/'datos/rama_2023_externo.csv'
STATIONS=EXP/'datos/estaciones_rama_incluidas.csv'; COVER23=EXP/'datos/cobertura_RAMA_2023_por_estacion_variable.csv'
GEOJSON=ROOT/'ZMVM_84_INEGI_2025.geojson'; O3_2024=ROOT/'evaluacion_temporal_o3_2024_v1/base_o3_2024.csv'
GASES=['O3_ppm','CO_ppm','NO2_ppm','SO2_ppm']; TARGETS={'PM2.5':'PM25_ug_m3','PM10':'PM10_ug_m3'}
HOLDOUT=['ACO','AJM','ATI','BJU','FAC','MON','SAG','TLI']; DEV_EXPECTED={'AJU','CAM','CCA','CHO','CUA','CUT','FAR','GAM','HGM','IZT','LLA','LPR','MER','MGH','NEZ','PED','SAC','SFE','TAH','TLA','UAX','UIZ','VIF','XAL'}
TRAIN_START,TRAIN_END='2022-01-01','2022-08-07'; VAL_START,VAL_END='2022-08-08','2022-10-19'
K=5; MIN_DONORS=3; POWER=2

def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def dist_km(a,b):
 lo1=np.radians(a[:,0])[:,None]; la1=np.radians(a[:,1])[:,None]
 lo2=np.radians(b[:,0])[None,:]; la2=np.radians(b[:,1])[None,:]
 h=np.sin((la2-la1)/2)**2+np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
 return 6371.0088*2*np.arcsin(np.sqrt(np.clip(h,0,1)))

def in_hull(points, p):
 try: return bool(Delaunay(points).find_simplex(p,tol=1e-10)>=0)
 except QhullError: return False

def interp(matrix, donors, j, xy, radius, k=K, min_n=MIN_DONORS):
 if not donors: return np.full(matrix.shape[0],np.nan)
 ds=dist_km(xy[j:j+1],xy[donors])[0]; order=np.argsort(ds)
 num=np.zeros(matrix.shape[0]); den=np.zeros(matrix.shape[0]); n=np.zeros(matrix.shape[0],dtype=np.int16)
 for pos in order:
  r=float(ds[pos])
  if r>radius: break
  v=matrix[:,donors[pos]]; use=np.isfinite(v)&(n<k)
  if use.any():
   w=1/max(r,1e-6)**POWER; num[use]+=v[use]*w; den[use]+=w; n[use]+=1
 out=np.full(matrix.shape[0],np.nan); ok=n>=min_n; out[ok]=num[ok]/den[ok]
 return out

def pip(ring,x,y):
 inside=False; j=len(ring)-1
 for i,(x1,y1) in enumerate(ring):
  x2,y2=ring[j]
  if ((y1>y)!=(y2>y)) and x<(x2-x1)*(y-y1)/(y2-y1+1e-30)+x1: inside=not inside
  j=i
 return inside

def in_feature(g,x,y):
 polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
 for poly in polys:
  if pip(poly[0],x,y) and not any(pip(r,x,y) for r in poly[1:]): return True
 return False

def metrics(y,p,threshold):
 ok=np.isfinite(y)&np.isfinite(p); y=y[ok]; p=p[ok]
 if not len(y): return {'n':0,'mae':None,'rmse':None,'r2':None,'bias':None,'n_high':0,'mae_high':None,'rmse_high':None,'bias_high':None}
 hi=y>=threshold
 return {'n':len(y),'mae':mean_absolute_error(y,p),'rmse':mean_squared_error(y,p)**.5,'r2':r2_score(y,p) if len(y)>1 else None,'bias':float(np.mean(p-y)),
         'n_high':int(hi.sum()),'mae_high':mean_absolute_error(y[hi],p[hi]) if hi.any() else None,
         'rmse_high':mean_squared_error(y[hi],p[hi])**.5 if hi.any() else None,'bias_high':float(np.mean(p[hi]-y[hi])) if hi.any() else None}

def csvout(df,name): df.to_csv(OUT/'resultados'/name,index=False,encoding='utf-8-sig')

def assess_coverage23():
 d=pd.read_csv(DATA23); d['fecha']=pd.to_datetime(d.fecha)
 pollcols={'O3':'O3_ppm','CO':'CO_ppm','NO2':'NO2_ppm','SO2':'SO2_ppm',**TARGETS}
 codes=sorted(d.station_code.unique()); cov=[]; monthly=[]
 for poll,col in pollcols.items():
  counts=d.groupby('station_code')[col].count()
  for s in codes:
   n=int(counts.get(s,0)); cov.append({'pollutant':poll,'station_code':s,'expected_hours':8760,'numeric_hours':n,'coverage_pct':100*n/8760,'meets_75pct':n>=6570})
  tmp=d.assign(month=d.fecha.dt.month).groupby(['station_code','month'])[col].count()
  for (s,m),n in tmp.items():
   exp=24*pd.Period(f'2023-{m:02d}').days_in_month
   monthly.append({'pollutant':poll,'station_code':s,'month':m,'expected_hours':exp,'numeric_hours':int(n),'coverage_pct':100*n/exp})
 c=pd.DataFrame(cov); annual=c.groupby('pollutant').agg(stations_any=('numeric_hours',lambda x:int((x>0).sum())),stations_ge75=('meets_75pct','sum'),numeric_hours=('numeric_hours','sum'),expected_station_hours=('expected_hours','sum')).reset_index()
 annual['coverage_pct']=100*annual.numeric_hours/annual.expected_station_hours
 concurrent=[]
 for target,col in TARGETS.items():
  for n in (3,4):
   for gs in itertools.combinations(GASES,n):
    ok=d[col].notna()
    for g in gs: ok &= d[g].notna()
    concurrent.append({'target':target,'n_gases':n,'predictors':'|'.join(g.replace('_ppm','') for g in gs),'complete_hours':int(ok.sum()),'stations':int(d.loc[ok,'station_code'].nunique())})
 gaps=[]
 for target,col in TARGETS.items():
  missing=d[col].isna()
  for label,mask in [(g.replace('_ppm',''),d[g].notna()) for g in GASES]+[('4_gases',d[GASES].notna().all(axis=1))]:
   gaps.append({'target':target,'support':label,'observed_rows':int(d[col].notna().sum()),'missing_rows':int(missing.sum()),'gap_rows_with_predictor':int((missing&mask).sum()),'stations_with_gap_support':int(d.loc[missing&mask,'station_code'].nunique())})
 csvout(c,'disponibilidad_estacion_contaminante_2023.csv'); csvout(annual,'disponibilidad_anual_contaminante_2023.csv')
 csvout(pd.DataFrame(concurrent),'disponibilidad_simultanea_predictores_2023.csv')
 csvout(pd.DataFrame(gaps),'huecos_con_soporte_gases_2023.csv'); csvout(pd.DataFrame(monthly),'disponibilidad_mensual_estacion_contaminante_2023.csv')
 return d,annual,pd.DataFrame(concurrent),pd.DataFrame(gaps)

def territorial():
 st=pd.read_csv(STATIONS); gj=json.loads(GEOJSON.read_text(encoding='utf-8')); feats=gj['features']; found=[]
 for _,r in st.iterrows():
  hit=next((f for f in feats if in_feature(f['geometry'],float(r.lon),float(r.lat))),None)
  found.append({'station_code':r.station_code,'station_name':r.station_name,'municipality_source':r.municipality,'state_source':r.state,'lat':r.lat,'lon':r.lon,'cvegeo':hit['properties']['cvegeo'] if hit else '', 'demarcation':hit['properties']['nomgeo'] if hit else ''})
 loc=pd.DataFrame(found); dem=[]
 for f in feats:
  p=f['properties']; rows=loc[loc.cvegeo==p['cvegeo']]
  dem.append({'cvegeo':p['cvegeo'],'demarcation':p['nomgeo'],'has_station':len(rows)>0,'station_count':len(rows),'stations':'|'.join(sorted(rows.station_code)),'interpretation':'station point only; no area-wide concentration attribution'})
 loc.to_csv(OUT/'resultados/estaciones_georreferenciadas_RAMA_2023.csv',index=False,encoding='utf-8-sig')
 dem=pd.DataFrame(dem); dem.to_csv(OUT/'resultados/cobertura_demarcacion_84_2023.csv',index=False,encoding='utf-8-sig')
 try:
  import matplotlib
  matplotlib.use('Agg')
  import matplotlib.pyplot as plt
  from matplotlib.patches import Polygon as Patch
  counts=dict(zip(dem.cvegeo,dem.station_count)); fig,ax=plt.subplots(figsize=(10,9),dpi=180)
  for f in feats:
   geom=f['geometry']; co=geom['coordinates']; polys=[co] if geom['type']=='Polygon' else co
   for poly in polys: ax.add_patch(Patch(np.asarray(poly[0]),closed=True,facecolor='#dbeafe' if counts.get(f['properties']['cvegeo'],0)>0 else '#f1f5f9',edgecolor='#64748b',linewidth=.35))
  ax.scatter(loc.lon,loc.lat,s=18,c='#d9480f',edgecolors='white',linewidths=.3,label='Estación RAMA',zorder=4)
  ax.set_title('RAMA 2023: presencia de estación por demarcación\nEl color indica presencia, no concentración ni representatividad'); ax.set_xlabel('Longitud'); ax.set_ylabel('Latitud'); ax.set_aspect('equal'); ax.grid(alpha=.15); ax.legend(); fig.tight_layout()
  fig.savefig(OUT/'figuras/cobertura_territorial_RAMA_2023.png',bbox_inches='tight'); plt.close(fig)
 except Exception as e: (OUT/'resultados/mapa_error.txt').write_text(repr(e),encoding='utf-8')
 return loc,dem

def validate22():
 d=pd.read_csv(DATA22); d['fecha']=pd.to_datetime(d.fecha); d['_day']=d.fecha.dt.strftime('%Y-%m-%d')
 codes=sorted(d.station_code.unique()); dev=[s for s in codes if s not in HOLDOUT]
 if set(dev)!=DEV_EXPECTED: raise ValueError('Development/holdout mismatch')
 sm=pd.read_csv(STATIONS).set_index('station_code').reindex(codes); xy=sm[['lon','lat']].to_numpy(float); ix={s:i for i,s in enumerate(codes)}
 ti=pd.MultiIndex.from_frame(d[['_day','hora_original']].drop_duplicates().sort_values(['_day','hora_original']))
 tid={k:i for i,k in enumerate(ti.tolist())}; rt=np.array([tid[k] for k in zip(d._day,d.hora_original)],int); rs=d.station_code.map(ix).to_numpy(int)
 mats={}
 for c in GASES+list(TARGETS.values()):
  mats[c]=d.pivot(index=['_day','hora_original'],columns='station_code',values=c).reindex(index=ti,columns=codes).to_numpy(float)
 did=[ix[s] for s in dev]; avg=float(np.mean(xy[:,1])); xy0=np.c_[xy[:,0]*math.cos(math.radians(avg)),xy[:,1]]
 kth=[]
 for j in did:
  donors=[i for i in did if i!=j]; kth.append(float(np.sort(dist_km(xy[j:j+1],xy[donors])[0])[min(K,len(donors))-1]))
 radius=float(np.quantile(kth,.95)); stat={}
 for j,s in enumerate(codes):
  donors=[i for i in did if i!=j]
  ds=np.sort(dist_km(xy[j:j+1],xy[donors])[0])
  stat[s]={'donors':donors,'inside':in_hull(xy0[donors],xy0[j]),'nearest_km':float(ds[0]),'kth_km':float(ds[min(K,len(ds))-1])}
  stat[s]['support']=stat[s]['inside'] and stat[s]['kth_km']<=radius
 # Freeze parameters before fitting any model.
 design={'experiment_id':'RAMA_spatiotemporal_PM_2022_v1','dates':{'train':[TRAIN_START,TRAIN_END],'temporal_validation':[VAL_START,VAL_END],'prior_2022_test_excluded':['2022-10-20','2022-12-31']},
         'holdout_sites':HOLDOUT,'development_sites':dev,'spatial':{'idw_power':POWER,'k':K,'min_donors':MIN_DONORS,'inside_convex_hull':True,'max_kth_donor_distance_km_p95':radius},
         'scopes':{'temporal_seen_station':'train Jan-Aug development sites; validate Aug-Oct same sites','spatial_same_period':'train Jan-Aug development sites; validate held-out sites in same Jan-Aug period','spatiotemporal_holdout':'train Jan-Aug development sites; validate held-out sites Aug-Oct'},
         'features':'3- and 4-gas sets plus cyclic hour/month and lat/lon; gases either observed at target station or IDW from development sensors excluding target station',
         'models':{'linear':'LinearRegression + StandardScaler','ridge':'Ridge(alpha=1) + StandardScaler','random_forest':'100 trees, max_depth=12, min_samples_leaf=4, seed 42','gradient_boosting':'100 trees, depth 2, Huber, learning_rate .05, min_samples_leaf 8, seed 42'},
         'common_cases':'observed target, all four observed gases, all four spatially interpolated gases supported, direct PM nearest and IDW supported; same rows for every method',
         'exclusion':'All eight heldout stations removed from model training and every spatial donor pool; development training gas-surface values leave their own station out.',
         'time_convention':'RAMA HORA 1-24 retained; no date/timezone shift.','warning':'Exploratory only; no external validation claim.'}
 (OUT/'configuracion_experimento.json').write_text(json.dumps(design,ensure_ascii=False,indent=2),encoding='utf-8')
 gasI={}; pmI={}
 for g in GASES:
  a=np.full_like(mats[g],np.nan)
  for s in codes:
   q=stat[s]
   if q['support']: a[:,ix[s]]=interp(mats[g],q['donors'],ix[s],xy,radius)
  gasI[g]=a
 for target,col in TARGETS.items():
  pmI[target]={m:np.full_like(mats[col],np.nan) for m in ['nearest','idw_p2_k5']}
  for s in codes:
   q=stat[s]
   if q['support']:
    pmI[target]['nearest'][:,ix[s]]=interp(mats[col],q['donors'],ix[s],xy,radius,k=1,min_n=1)
    pmI[target]['idw_p2_k5'][:,ix[s]]=interp(mats[col],q['donors'],ix[s],xy,radius)
 for g in GASES: d[g+'_spatial_idw']=gasI[g][rt,rs]
 for target in TARGETS:
  for method,a in pmI[target].items(): d[target+'_'+method]=a[rt,rs]
 h=d.hora_original.to_numpy(float); m=d.fecha.dt.month.to_numpy(float)
 d['hour_sin']=np.sin(2*np.pi*(h-1)/24); d['hour_cos']=np.cos(2*np.pi*(h-1)/24)
 d['month_sin']=np.sin(2*np.pi*(m-1)/12); d['month_cos']=np.cos(2*np.pi*(m-1)/12)
 context=['hour_sin','hour_cos','month_sin','month_cos','lat','lon']; gassets={'4g':GASES.copy()}
 for omit in GASES: gassets['3g_without_'+omit.replace('_ppm','')]=[g for g in GASES if g!=omit]
 train_time=d.fecha.between(TRAIN_START,TRAIN_END); val_time=d.fecha.between(VAL_START,VAL_END); dev_mask=d.station_code.isin(dev)
 all_local=d[GASES].notna().all(axis=1); all_i=d[[g+'_spatial_idw' for g in GASES]].notna().all(axis=1)
 spatial_ok=d.station_code.map({s:v['support'] for s,v in stat.items()})
 scopes={'temporal_seen_station':dev_mask&val_time,'spatial_same_period':d.station_code.isin(HOLDOUT)&train_time,'spatiotemporal_holdout':d.station_code.isin(HOLDOUT)&val_time}
 train_base=train_time&dev_mask&all_local&all_i&spatial_ok
 metrics=[]; coverage=[]; bysite=[]; predrows=[]; summary_support=[]
 families=['linear','ridge','random_forest','gradient_boosting']
 for target,col in TARGETS.items():
  trainmask=train_base&d[col].notna(); tr=d.loc[trainmask].copy(); ytr=tr[col].to_numpy(float)
  if len(tr)==0: raise ValueError('empty train '+target)
  threshold=float(tr[col].quantile(.9)); fitted={}
  for mode in ['observed','spatial_idw']:
   for setname,gs in gassets.items():
    feats=(gs if mode=='observed' else [g+'_spatial_idw' for g in gs])+context
    X=tr[feats].to_numpy(float)
    for family in families:
     if family=='linear': model=make_pipeline(StandardScaler(),LinearRegression())
     elif family=='ridge': model=make_pipeline(StandardScaler(),Ridge(alpha=1.0))
     elif family=='random_forest': model=RandomForestRegressor(n_estimators=100,max_depth=12,min_samples_leaf=4,random_state=42,n_jobs=-1)
     else: model=GradientBoostingRegressor(n_estimators=100,learning_rate=.05,max_depth=2,min_samples_leaf=8,loss='huber',random_state=42)
     model.fit(X,ytr); name=f'{family}__{mode}__{setname}'; fitted[name]=(model,feats)
  for scope,smask in scopes.items():
   target_obs=smask&d[col].notna(); den=int(target_obs.sum())
   common=smask&d[col].notna()&all_local&all_i&spatial_ok&d[target+'_nearest'].notna()&d[target+'_idw_p2_k5'].notna()
   test=d.loc[common].copy(); yy=test[col].to_numpy(float)
   preds={'nearest_neighbor':test[target+'_nearest'].to_numpy(float),'idw_pm_direct_p2_k5':test[target+'_idw_p2_k5'].to_numpy(float)}
   for name,(model,feats) in fitted.items(): preds[name]=model.predict(test[feats].to_numpy(float)) if len(test) else np.array([])
   for name,p in preds.items():
    z=metrics_fn=metrics_calc(yy,p,threshold)
    metrics.append({'target':target,'evaluation_scope':scope,'method':name,'n_common_cases':z['n'],'n_stations':test.station_code.nunique(),'mae':z['mae'],'rmse':z['rmse'],'r2':z['r2'],'bias_est_minus_obs':z['bias'],'threshold_high_p90_train_dev':threshold,'n_high':z['n_high'],'mae_high':z['mae_high'],'rmse_high':z['rmse_high'],'bias_high':z['bias_high'],'training_n':len(tr),'training_stations':tr.station_code.nunique(),'exploratory':True})
    for s,sub in test.groupby('station_code'):
     loc=test.index.get_indexer(sub.index); zz=metrics_calc(sub[col].to_numpy(float),p[loc],threshold)
     bysite.append({'target':target,'evaluation_scope':scope,'method':name,'station_code':s,**zz})
    for q,(_,r) in enumerate(test.iterrows()):
     predrows.append({'target':target,'evaluation_scope':scope,'method':name,'station_code':r.station_code,'fecha':r._day,'hora_original':int(r.hora_original),'observed':yy[q],'predicted':p[q],'error_est_minus_obs':p[q]-yy[q]})
   # Per-method valid-label coverage, with its own selected inputs; metrics still restricted to common cases above.
   for name,(model,feats) in fitted.items():
    avail=target_obs&d[feats].notna().all(axis=1); coverage.append({'target':target,'evaluation_scope':scope,'method':name,'target_observed_rows':den,'supported_rows':int(avail.sum()),'coverage_pct':100*avail.sum()/den if den else None,'basis':'input availability; detailed error metrics above use common cases'})
   for name in ['nearest_neighbor','idw_pm_direct_p2_k5']:
    avail=target_obs&d[target+'_'+('nearest' if name=='nearest_neighbor' else 'idw_p2_k5')].notna()
    coverage.append({'target':target,'evaluation_scope':scope,'method':name,'target_observed_rows':den,'supported_rows':int(avail.sum()),'coverage_pct':100*avail.sum()/den if den else None,'basis':'spatial support; detailed error metrics above use common cases'})
   supported=target_obs&spatial_ok
   summary_support.append({'target':target,'evaluation_scope':scope,'candidate_target_observed_rows':den,'spatially_supported_rows':int(supported.sum()),'coverage_pct':100*supported.sum()/den if den else None,'sites_with_target':d.loc[target_obs,'station_code'].nunique(),'sites_inside_support':d.loc[supported,'station_code'].nunique()})
 return pd.DataFrame(metrics),pd.DataFrame(coverage),pd.DataFrame(bysite),pd.DataFrame(predrows),pd.DataFrame(summary_support),radius,stat

def metrics_calc(y,p,threshold):
 ok=np.isfinite(y)&np.isfinite(p); y=np.asarray(y)[ok]; p=np.asarray(p)[ok]
 if not len(y): return {'n':0,'mae':None,'rmse':None,'r2':None,'bias':None,'n_high':0,'mae_high':None,'rmse_high':None,'bias_high':None}
 hi=y>=threshold
 return {'n':int(len(y)),'mae':float(mean_absolute_error(y,p)),'rmse':float(mean_squared_error(y,p)**.5),'r2':float(r2_score(y,p)) if len(y)>1 else None,'bias':float(np.mean(p-y)),
 'n_high':int(hi.sum()),'mae_high':float(mean_absolute_error(y[hi],p[hi])) if hi.any() else None,'rmse_high':float(mean_squared_error(y[hi],p[hi])**.5) if hi.any() else None,'bias_high':float(np.mean(p[hi]-y[hi])) if hi.any() else None}

def compare_gas_counts(model_metrics):
 m=model_metrics[model_metrics.method.str.contains('__')].copy()
 parts=m.method.str.split('__',expand=True)
 m['family']=parts[0]; m['mode']=parts[1]; m['gas_set']=parts[2]
 rows=[]
 for (target,scope,mode,family),g in m.groupby(['target','evaluation_scope','mode','family']):
  four=g[g.gas_set=='4g']; three=g[g.gas_set.str.startswith('3g_')]
  if len(four) and len(three):
   a=four.iloc[0]; b=three.sort_values(['mae','rmse']).iloc[0]
   rows.append({'target':target,'scope':scope,'predictor_mode':mode,'family':family,
    'mae_4g':a.mae,'mae_best_3g':b.mae,'best_3g_set':b.gas_set,
    'delta_3g_minus_4g':b.mae-a.mae,'rmse_4g':a.rmse,'rmse_best_3g':b.rmse,
    'common_n':a.n_common_cases,'stations':a.n_stations})
 return pd.DataFrame(rows)

def main():
 for p in [DATA22,DATA23,STATIONS,COVER23,GEOJSON,OUT/'originales/22RAMA.zip',OUT/'originales/23RAMA.zip']:
  if not p.exists(): raise FileNotFoundError(p)
 archives=[]
 for p in [OUT/'originales/22RAMA.zip',OUT/'originales/23RAMA.zip']:
  with zipfile.ZipFile(p) as z: archives.append({'path':str(p.relative_to(ROOT)),'sha256':digest(p),'bytes':p.stat().st_size,'crc_error':z.testzip()})
 sources=[OUT/'originales/22RAMA.zip',OUT/'originales/23RAMA.zip',DATA22,DATA23,STATIONS,COVER23,GEOJSON,O3_2024,ROOT/'evaluacion_temporal_o3_2024_v1/base_o3_2024.manifiesto.json']
 manifest={'generated':'2026-12-16','files':[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':digest(p)} for p in sources if p.exists()],
 'missing':[str(p.relative_to(ROOT)) for p in sources if not p.exists()],
 'original_zip_crc':archives,'units':{'O3':'ppb->ppm x0.001','CO':'ppm','NO2':'ppb->ppm x0.001','SO2':'ppb->ppm x0.001','PM2.5':'ug/m3','PM10':'ug/m3'},
 'missing_codes':'-99/blanks standardized to missing; zero retained','time':'RAMA HORA 1-24 retained; no date or timezone shift'}
 (OUT/'manifiesto_fuentes.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
 d23,annual,concurrent,gaps=assess_coverage23(); loc,dem=territorial()
 met,cov,site,preds,support,radius,stat=validate22()
 csvout(met,'metricas_comparacion_comun_2022.csv'); csvout(cov,'cobertura_individual_2022.csv'); csvout(compare_gas_counts(met),'comparacion_3_vs_4_gases_2022.csv')
 csvout(site,'metricas_por_estacion_2022.csv'); csvout(support,'soporte_espacial_validacion_2022.csv')
 preds.to_csv(OUT/'resultados/predicciones_casos_comunes_2022.csv.gz',index=False,compression='gzip')
 pd.DataFrame([{'station_code':s,'inside_hull':v['inside'],'spatial_support':v['support'],'nearest_donor_km':v['nearest_km'],'fifth_donor_km':v['kth_km']} for s,v in stat.items()]).to_csv(OUT/'resultados/soporte_por_estacion_2022.csv',index=False,encoding='utf-8-sig')
 old23=pd.read_csv(DATA23); pcols={**{'O3':'O3_ppm','CO':'CO_ppm','NO2':'NO2_ppm','SO2':'SO2_ppm'},**TARGETS}
 by=old23.groupby('station_code')[list(pcols.values())].count()
 by2=[]
 for poll,c in pcols.items():
  for s,n in by[c].items(): by2.append({'pollutant':poll,'station_code':s,'numeric_hours':int(n),'coverage_pct':100*n/8760})
 sources_review=[
 {'source':'RAMA 2023','availability':'verified local six-pollutant annual source','note':'used only for data coverage, concurrent predictors, and potential gaps; no 2023 model scoring/selection'},
 {'source':'RAMA 2024','availability':'official annual portal, local download blocked','note':'HEAD for 24RAMA.zip denied by socket/network policy; no source bytes/hash; not an external PM test'},
 {'source':'REDMET','availability':'official annual hourly archive portal; local data absent','note':'24REDMET.zip HEAD blocked; meteorological variables not tested'},
 {'source':'SINAICA O3 2024','availability':'prior local partial archive; 27 series recovered','note':'O3 only; five station routes absent; not a PM external evaluation'},
 {'source':'INECC Hidalgo','availability':'local validated CSV for 2022 only','note':'9 network stations, 4 in 84 polygons per source manifest; local hour labels 0-23 versus RAMA 1-24; keep sources separate pending clock harmonization'},
 {'source':'SINAICA Morelos','availability':'official system/station catalog present; no compatible local hourly dataset verified','note':'potential regional extension outside current 84-demarcation scope; do not attribute to ZMVM polygon surface'}
 ]
 pd.DataFrame(sources_review).to_csv(OUT/'resultados/estado_fuentes_externas.csv',index=False,encoding='utf-8-sig')

 # Coverage opportunities in 2023 are counts only. No model is selected or scored on the old external cohort.
 d=old23.copy(); gap_summary=[]
 dev_codes=[s for s in sorted(d.station_code.unique()) if s not in HOLDOUT]
 sm=pd.read_csv(STATIONS).set_index('station_code').reindex(sorted(d.station_code.unique())); codes=list(sm.index); xy=sm[['lon','lat']].to_numpy(float); ix={s:i for i,s in enumerate(codes)}; dev_idx=[ix[s] for s in dev_codes]
 avg=float(np.mean(xy[:,1])); xy0=np.c_[xy[:,0]*math.cos(math.radians(avg)),xy[:,1]]
 # For 2023 coverage counts only, construct same-hour support from the 24 development stations, leaving target out.
 t=pd.MultiIndex.from_frame(d[['fecha','hora_original']].drop_duplicates().sort_values(['fecha','hora_original']))
 tid={k:i for i,k in enumerate(t.tolist())}; d['fecha_key']=pd.to_datetime(d.fecha).dt.strftime('%Y-%m-%d')
 d['_t']= [tid[k] for k in zip(d.fecha_key,d.hora_original)]
 # Per-target static support threshold based only on development geometry.
 kth=[]
 for j in dev_idx:
  donors=[i for i in dev_idx if i!=j]; kth.append(float(np.sort(dist_km(xy[j:j+1],xy[donors])[0])[min(K,len(donors))-1]))
 radius23=float(np.quantile(kth,.95)); stat23={}
 for s in codes:
  j=ix[s]; donors=[i for i in dev_idx if i!=j]; dist=np.sort(dist_km(xy[j:j+1],xy[donors])[0])
  stat23[s]={'donors':donors,'support':in_hull(xy0[donors],xy0[j]) and dist[min(K,len(dist))-1]<=radius23}
 for target,col in TARGETS.items():
  # Existing RAMA measurements vs number of gaps with complete four-gas local predictors.
  local4=d[GASES].notna().all(axis=1); missing=d[col].isna()
  nobs=int(d[col].notna().sum()); nmiss=int(missing.sum()); ngas=int((missing&local4).sum())
  # Particle IDW support uses measured target values only at development stations; no target site enters its donors.
  wide=d.pivot(index=['fecha','hora_original'],columns='station_code',values=col).reindex(index=t,columns=codes).to_numpy(float)
  imat=np.full_like(wide,np.nan)
  for s in codes:
   q=stat23[s]
   if q['support']: imat[:,ix[s]]=interp(wide,q['donors'],ix[s],xy,radius23)
  idw=imat[d['_t'].to_numpy(int),d.station_code.map(ix).to_numpy(int)]
  nsp=int((missing&np.isfinite(idw)).sum())
  gap_summary.append({'target':target,'direct_observed_records':nobs,'annual_station_hour_slots':len(d),
    'direct_observed_pct':100*nobs/len(d),'missing_slots':nmiss,'gapfill_support_four_local_gases':ngas,
    'gapfill_support_four_local_gases_pct_of_missing':100*ngas/nmiss if nmiss else None,
    'spatial_idw_support_from_development_network':nsp,'spatial_idw_pct_of_missing':100*nsp/nmiss if nmiss else None,
    'union_support_any_method':int((missing&(local4|np.isfinite(idw))).sum()),
    'warning':'availability only; values are not emitted, scored, or treated as observations'})
 pd.DataFrame(gap_summary).to_csv(OUT/'resultados/cuantificacion_mejora_disponibilidad_PM_2023.csv',index=False,encoding='utf-8-sig')
 summary={'demarcations_total':int(len(dem)),'demarcations_with_station':int(dem.has_station.sum()),'demarcations_without_station':int((~dem.has_station).sum()),
 'ramas_station_count':int(len(loc)),'stations_inside_geometry':int((loc.cvegeo.astype(str)!='').sum()),'spatial_distance_threshold_km':radius,
 'annual_coverage':annual.to_dict(orient='records'),'predictor_concurrency_four_gas':concurrent[concurrent.n_gases==4].to_dict(orient='records'),
 'model_top_by_scope':[],'support_summary':support.to_dict(orient='records'),'gap_coverage':gap_summary,
 'external_2023_used_for_model_selection_or_scoring':False,'external_2024_PM_verified':False,'final_zip_generated':False,'project_approved':False}
 for (target,scope),g in met.groupby(['target','evaluation_scope']):
  for _,r in g.sort_values(['mae','rmse']).head(4).iterrows():
   summary['model_top_by_scope'].append({'target':target,'scope':scope,'method':r.method,'n':int(r.n_common_cases),'stations':int(r.n_stations),'mae':r.mae,'rmse':r.rmse,'r2':r.r2,'bias':r.bias_est_minus_obs,'mae_high':r.mae_high,'bias_high':r.bias_high})
 (OUT/'resultados/resumen_ejecutivo.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'output':str(OUT),'annual_coverage':summary['annual_coverage'],'demarcations_with_station':summary['demarcations_with_station'],'demarcations_without_station':summary['demarcations_without_station'],'distance_threshold_km':radius,'support_summary':summary['support_summary'],'gap_coverage':gap_summary,'top_models':summary['model_top_by_scope']},ensure_ascii=False,indent=2))
if __name__=='__main__': main()

const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const ppm = v => v == null ? 'Sin dato' : `${Number(v).toFixed(6)} ppm`;
const fmt = (v,n=2) => v == null || v === '' ? '—' : Number(v).toFixed(n);
const RAD = Math.PI / 180, COS = Math.cos(19.424722222222 * RAD);
let mapData, appInfo, lastResult, selectedPoint = {lat:19.4,lon:-99.12}, requestId=0;
let canvas, ctx, rect, center = {x:0,y:0}, scale = 1, zoom = 1, dragging = null;
let supportData, supportCanvas, supportCtx, supportRect, supportCenter, supportScale, selectedSupportId=null, supportRequestId=0;
const supportColors=['#b7c0c4','#afdfd2','#63bdae','#278c83','#15595f'];
function supportBand(pct){return pct===0?0:pct<=25?1:pct<=50?2:pct<=75?3:4;}
function supportScreen(lon,lat){const p=world(lon,lat);return{x:supportRect.width/2+(p.x-supportCenter.x)*supportScale,y:supportRect.height/2-(p.y-supportCenter.y)*supportScale};}
function supportResize(){
  if($('support-section').hidden||!supportData)return;
  supportRect=supportCanvas.getBoundingClientRect();const dpr=window.devicePixelRatio||1;
  supportCanvas.width=Math.round(supportRect.width*dpr);supportCanvas.height=Math.round(supportRect.height*dpr);
  supportCtx.setTransform(dpr,0,0,dpr,0,0);
  const bounds=mapData.municipalities.map(m=>m.bbox);
  const west=Math.min(...bounds.map(b=>b[0]))*COS,east=Math.max(...bounds.map(b=>b[2]))*COS;
  const south=Math.min(...bounds.map(b=>b[1])),north=Math.max(...bounds.map(b=>b[3]));
  supportCenter={x:(west+east)/2,y:(south+north)/2};
  supportScale=Math.min(supportRect.width/(east-west+0.13),supportRect.height/(north-south+0.13));
  drawSupport();
}
function drawSupport(){
  if(!supportData||!supportRect)return;
  const c=supportCtx;c.clearRect(0,0,supportRect.width,supportRect.height);
  c.fillStyle='#f7fbfa';c.fillRect(0,0,supportRect.width,supportRect.height);
  for(const m of mapData.municipalities){
    c.beginPath();for(const polygon of m.polygons)for(const ring of polygon){ring.forEach(([lon,lat],i)=>{const p=supportScreen(lon,lat);i?c.lineTo(p.x,p.y):c.moveTo(p.x,p.y);});c.closePath();}
    c.strokeStyle='#b6c9c7';c.lineWidth=.65;c.stroke();
  }
  for(const point of supportData.points){const p=supportScreen(point.lon,point.lat);if(p.x<0||p.x>supportRect.width||p.y<0||p.y>supportRect.height)continue;
    c.beginPath();c.arc(p.x,p.y,2.7,0,2*Math.PI);c.fillStyle=supportColors[supportBand(point.support_pct)];c.fill();
  }
  const selected=supportData.points.find(p=>p.id===selectedSupportId);
  if(selected){const p=supportScreen(selected.lon,selected.lat);c.beginPath();c.arc(p.x,p.y,7,0,2*Math.PI);c.strokeStyle='#e46837';c.lineWidth=2.5;c.stroke();}
}
function chooseSupportPoint(id, updateInput=true){
  const point=supportData?.points.find(p=>p.id===id);
  if(!point){$('support-detail').textContent='No existe ese ID en la malla conservada de 2 321 puntos.';$('support-consult').disabled=true;selectedSupportId=null;drawSupport();return;}
  selectedSupportId=point.id;if(updateInput)$('support-point-id').value=point.id;$('support-consult').disabled=false;
  $('support-detail').textContent=`${point.id} · ${point.municipality} (${point.cvegeo}) · ${point.lat.toFixed(6)}, ${point.lon.toFixed(6)} · ${point.support_hours} de ${supportData.hours} etiquetas con soporte (${point.support_pct.toFixed(2)} %) en ${supportData.period}.`;
  drawSupport();
}
async function loadSupport(){
  const period=$('support-period').value,mine=++supportRequestId;
  $('support-denominator').textContent='Cargando soporte…';
  try{const response=await fetch(`/api/support?period=${encodeURIComponent(period)}`),data=await response.json();if(mine!==supportRequestId)return;if(!response.ok)throw Error(data.error);
    supportData=data;$('support-denominator').textContent=`${period==='2023'?'Año 2023':period} · ${data.hours} etiquetas horarias por punto · ${data.grid_points} puntos · red principal de ${data.stations} estaciones`;
    const bins=[0,0,0,0,0];data.points.forEach(p=>bins[supportBand(p.support_pct)]++);
    $('support-bins').textContent=`Puntos por intervalo de la leyenda: 0 %: ${bins[0]}; más de 0 a 25 %: ${bins[1]}; más de 25 a 50 %: ${bins[2]}; más de 50 a 75 %: ${bins[3]}; más de 75 a 100 %: ${bins[4]}. Son conteos de puntos, no superficie.`;
    if(selectedSupportId)chooseSupportPoint(selectedSupportId,false);else supportResize();
  }catch(e){if(mine===supportRequestId)$('support-denominator').textContent='No se pudo leer el soporte local: '+e.message;}
}
function nearestSupportPoint(x,y){if(!supportData||!supportRect)return null;let best=null,distance=9;
  for(const point of supportData.points){const p=supportScreen(point.lon,point.lat),d=Math.hypot(p.x-x,p.y-y);if(d<distance){best=point;distance=d;}}return best;
}
function showTab(name){for(const tab of ['map','support','metrics']){$(`tab-${tab}`).classList.toggle('active',tab===name);$(`${tab}-section`).hidden=tab!==name;}if(name==='map')resize();if(name==='support')supportResize();}

const world = (lon,lat) => ({x:lon*COS,y:lat});
const screen = (lon,lat) => {const p=world(lon,lat);return {x:rect.width/2+(p.x-center.x)*scale*zoom,y:rect.height/2-(p.y-center.y)*scale*zoom};};
const geoAt = (x,y) => ({lon:(center.x+(x-rect.width/2)/(scale*zoom))/COS,lat:center.y-(y-rect.height/2)/(scale*zoom)});
function setupView(){
  const bounds=mapData.municipalities.length?mapData.municipalities.map(m=>m.bbox):mapData.stations.map(s=>[s.lon,s.lat,s.lon,s.lat]);
  const west=Math.min(...bounds.map(b=>b[0]))*COS,east=Math.max(...bounds.map(b=>b[2]))*COS;
  const south=Math.min(...bounds.map(b=>b[1])),north=Math.max(...bounds.map(b=>b[3]));
  center={x:(west+east)/2,y:(south+north)/2}; scale=Math.min(rect.width/(east-west+0.13),rect.height/(north-south+0.13));zoom=1;
}
function resize(){
  const r=canvas.getBoundingClientRect();rect={width:r.width,height:r.height};
  const dpr=window.devicePixelRatio||1;canvas.width=Math.round(r.width*dpr);canvas.height=Math.round(r.height*dpr);
  ctx.setTransform(dpr,0,0,dpr,0,0);if(mapData){if(!scale)setupView();draw();}
}
function pathPolygon(polygons){
  ctx.beginPath();for(const polygon of polygons)for(const ring of polygon){let first=true;for(const [lon,lat] of ring){const p=screen(lon,lat);if(first){ctx.moveTo(p.x,p.y);first=false;}else ctx.lineTo(p.x,p.y);}ctx.closePath();}
}
function projectHull(hull){
  const projection={r:6371008.8,lat0:19.424722222222,lon0:-99.119722222222};
  return hull.map(([x,y])=>[projection.lon0+x/(projection.r*COS)*180/Math.PI,projection.lat0+y/projection.r*180/Math.PI]);
}
function drawMapLabels(donors){
  const occupied=[],overlaps=(a,b)=>a.x<b.x+b.w+3&&a.x+a.w+3>b.x&&a.y<b.y+b.h+3&&a.y+a.h+3>b.y;
  for(const s of mapData.stations){const p=screen(s.lon,s.lat);occupied.push({x:p.x-9,y:p.y-9,w:18,h:18});}
  if(selectedPoint){const p=screen(selectedPoint.lon,selectedPoint.lat);occupied.push({x:p.x-11,y:p.y-11,w:22,h:22});}
  const target=lastResult?.target;
  const ordered=[...mapData.stations].sort((a,b)=>Number(donors.has(b.code))-Number(donors.has(a.code))||Number(b.code===target)-Number(a.code===target)||a.code.localeCompare(b.code));
  const drawStations=highlightedOnly=>{for(const s of ordered){
    const highlighted=donors.has(s.code)||s.code===target;
    if(highlighted!==highlightedOnly)continue;
    if(!highlighted&&zoom<1.6)continue;
    const p=screen(s.lon,s.lat);if(p.x<0||p.x>rect.width||p.y<0||p.y>rect.height)continue;
    ctx.font=`${highlighted?'bold ':''}11px Segoe UI,Arial`;
    const w=Math.ceil(ctx.measureText(s.code).width)+10,h=17;
    const choices=[[p.x+13,p.y-20],[p.x+13,p.y+5],[p.x-w-13,p.y-20],[p.x-w-13,p.y+5],
      [p.x-w/2,p.y-35],[p.x-w/2,p.y+20],[p.x+19,p.y-7],[p.x-w-19,p.y-7]];
    const pos=choices.map(([x,y])=>({x,y,w,h})).find(box=>box.x>=3&&box.y>=3&&box.x+box.w<rect.width-3&&box.y+box.h<rect.height-3&&!occupied.some(other=>overlaps(box,other)));
    if(!pos)continue;
    ctx.fillStyle=highlighted?'#fffaf0ed':'#ffffffd9';ctx.fillRect(pos.x,pos.y,pos.w,pos.h);
    ctx.fillStyle=highlighted?'#533078':'#315763';ctx.fillText(s.code,pos.x+5,pos.y+12);
    occupied.push(pos);
  }};
  drawStations(true);
  if(zoom>=1.4){
    const municipalities=[...mapData.municipalities].sort((a,b)=>
      (b.bbox[2]-b.bbox[0])*(b.bbox[3]-b.bbox[1])-(a.bbox[2]-a.bbox[0])*(a.bbox[3]-a.bbox[1]));
    let drawn=0;
    for(const m of municipalities){
      if(drawn>=(zoom<4?12:25))break;
      if(!m.label)continue;
      const [lon,lat]=m.label;
      const p=screen(lon,lat);ctx.font='10px Segoe UI,Arial';const w=ctx.measureText(m.name).width+4;
      const box={x:p.x-w/2,y:p.y-7,w,h:14};
      if(box.x<3||box.y<3||box.x+box.w>rect.width-3||box.y+box.h>rect.height-3||occupied.some(other=>overlaps(box,other)))continue;
      ctx.fillStyle='#4b6c70';ctx.fillText(m.name,box.x+2,box.y+10);occupied.push(box);drawn++;
    }
  }
  drawStations(false);
}
function draw(){
  if(!mapData)return;
  ctx.clearRect(0,0,rect.width,rect.height);ctx.fillStyle='#f7fbfa';ctx.fillRect(0,0,rect.width,rect.height);
  ctx.strokeStyle='#dbe9e7';ctx.lineWidth=1;
  const selected=$('municipality').value;
  for(const m of mapData.municipalities){
    pathPolygon(m.polygons);ctx.fillStyle=m.id===selected?'#b5ddcf':'#dfece7';ctx.fill('evenodd');ctx.strokeStyle=m.id===selected?'#448d7a':'#9abbb4';ctx.lineWidth=m.id===selected?1.6:.7;ctx.stroke();
  }
  if(lastResult?.result?.hull?.length){
    const pts=projectHull(lastResult.result.hull);ctx.beginPath();pts.forEach(([lon,lat],i)=>{const p=screen(lon,lat);i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y);});ctx.closePath();
    ctx.fillStyle='#ee845333';ctx.fill();ctx.strokeStyle='#ed7950';ctx.lineWidth=2;ctx.stroke();
  }
  const donorRanks=new Map(lastResult?.result?.selected?.map((d,i)=>[d.code,i+1])||[]);
  const donors=new Set(donorRanks.keys());
  for(const s of mapData.stations){
    const p=screen(s.lon,s.lat);if(p.x<-30||p.x>rect.width+30||p.y<-30||p.y>rect.height+30)continue;
    const donor=donors.has(s.code),hasData=lastResult?.measurements?.[s.code]!=null;
    ctx.beginPath();ctx.arc(p.x,p.y,donor?9:5.2,0,2*Math.PI);ctx.fillStyle=donor?'#713f9f':hasData?'#08796f':'#a5b0b8';ctx.fill();ctx.lineWidth=2;ctx.strokeStyle='#fff';ctx.stroke();
    if(donor){ctx.font='bold 10px Segoe UI,Arial';ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(String(donorRanks.get(s.code)),p.x,p.y+.5);ctx.textAlign='left';ctx.textBaseline='alphabetic';}
    if(s.external){ctx.beginPath();ctx.arc(p.x,p.y,donor?10.5:8.7,0,2*Math.PI);ctx.strokeStyle='#313f52';ctx.lineWidth=1.7;ctx.stroke();}
  }
  const p=selectedPoint&&screen(selectedPoint.lon,selectedPoint.lat);
  if(p){ctx.beginPath();ctx.arc(p.x,p.y,9,0,2*Math.PI);ctx.fillStyle='#eb6847';ctx.fill();ctx.lineWidth=3;ctx.strokeStyle='#fff';ctx.stroke();ctx.beginPath();ctx.arc(p.x,p.y,2.4,0,2*Math.PI);ctx.fillStyle='#fff';ctx.fill();}
  drawMapLabels(donors);
}
function ringState(lon,lat,ring){let inside=false;let [x0,y0]=ring[ring.length-1];for(const [x1,y1] of ring){const cross=(lon-x0)*(y1-y0)-(lat-y0)*(x1-x0);if(Math.abs(cross)<=1e-13&&Math.min(x0,x1)<=lon&&lon<=Math.max(x0,x1)&&Math.min(y0,y1)<=lat&&lat<=Math.max(y0,y1))return 0;if((y0>lat)!=(y1>lat)){const at=x0+(lat-y0)*(x1-x0)/(y1-y0);if(at>lon)inside=!inside;}x0=x1;y0=y1;}return inside?1:-1;}
function municipalityAt(lat,lon){for(const m of mapData.municipalities){const b=m.bbox;if(lon<b[0]||lon>b[2]||lat<b[1]||lat>b[3])continue;for(const poly of m.polygons){const outer=ringState(lon,lat,poly[0]);if(outer<0)continue;if(outer===0||poly.slice(1).every(h=>ringState(lon,lat,h)<=0))return m;}}return null;}
function stationAt(x,y){for(const s of mapData.stations){const p=screen(s.lon,s.lat);if(Math.hypot(p.x-x,p.y-y)<=10)return s;}return null;}
function pointerPos(e){const r=canvas.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top};}
function setPoint(lat,lon){selectedPoint={lat,lon};$('lat').value=lat.toFixed(9);$('lon').value=lon.toFixed(9);draw();}
function zoomAt(factor,x=rect.width/2,y=rect.height/2){const before=geoAt(x,y);zoom=Math.max(.7,Math.min(25,zoom*factor));const after=geoAt(x,y);center.x+=(before.lon-after.lon)*COS;center.y+=before.lat-after.lat;draw();}
function initMap(){
  canvas=$('map');ctx=canvas.getContext('2d');resize();setupView();draw();window.addEventListener('resize',resize);
  canvas.addEventListener('pointerdown',e=>{canvas.setPointerCapture(e.pointerId);dragging={...pointerPos(e),cx:center.x,cy:center.y,moved:false};});
  canvas.addEventListener('pointermove',e=>{const p=pointerPos(e),geo=geoAt(p.x,p.y);$('map-coords').textContent=`${geo.lat.toFixed(5)}, ${geo.lon.toFixed(5)}`;
    if(dragging){const dx=p.x-dragging.x,dy=p.y-dragging.y;if(Math.hypot(dx,dy)>4)dragging.moved=true;if(dragging.moved){center.x=dragging.cx-dx/(scale*zoom);center.y=dragging.cy+dy/(scale*zoom);draw();}}
    const m=municipalityAt(geo.lat,geo.lon),s=stationAt(p.x,p.y),tip=$('map-tooltip');if((m||s)&&!dragging?.moved){const v=lastResult?.measurements?.[s?.code];tip.textContent=s?`${s.code} · ${s.name}${s.external?' · externa':''} · ${v==null?'sin dato':ppm(v)}`:m.name;tip.style.left=Math.max(0,Math.min(p.x+14,rect.width-220))+'px';tip.style.top=Math.max(0,Math.min(p.y+14,rect.height-35))+'px';tip.hidden=false;}else tip.hidden=true;
  });
  canvas.addEventListener('pointerup',e=>{const p=pointerPos(e),moved=dragging?.moved;dragging=null;if(!moved&&document.querySelector('input[name="mode"]:checked').value==='consulta'){const geo=geoAt(p.x,p.y);setPoint(geo.lat,geo.lon);$('municipality').value=municipalityAt(geo.lat,geo.lon)?.id||'';estimate();}});
  canvas.addEventListener('pointerleave',()=>{$('map-tooltip').hidden=true;});
  canvas.addEventListener('wheel',e=>{e.preventDefault();const p=pointerPos(e);zoomAt(e.deltaY<0?1.25:.8,p.x,p.y);},{passive:false});
  $('zoom-in').onclick=()=>zoomAt(1.4);$('zoom-out').onclick=()=>zoomAt(1/1.4);$('reset-view').onclick=()=>{setupView();draw();};$('center-point').onclick=()=>{center=world(selectedPoint.lon,selectedPoint.lat);zoom=Math.max(zoom,3);draw();};
}
function fitStationAndDonors(){const donors=lastResult?.result?.selected||[];if(!donors.length){center=world(selectedPoint.lon,selectedPoint.lat);zoom=Math.max(zoom,3);draw();return;}const points=[selectedPoint,...donors.map(d=>mapData.stations.find(s=>s.code===d.code))];const xs=points.map(p=>world(p.lon,p.lat).x),ys=points.map(p=>p.lat);center={x:(Math.min(...xs)+Math.max(...xs))/2,y:(Math.min(...ys)+Math.max(...ys))/2};zoom=Math.max(1.5,Math.min(15,Math.min(rect.width/(Math.max(...xs)-Math.min(...xs)+.08),rect.height/(Math.max(...ys)-Math.min(...ys)+.08))/scale));draw();}
function selectedValues(){return {date:$('date').value,hour:Number($('hour').value),mode:document.querySelector('input[name="mode"]:checked').value,lat:Number($('lat').value),lon:Number($('lon').value),target:$('target').value};}
function setDemoHours(){
  const old=$('hour').value;$('hour').replaceChildren();
  for(const label of appInfo.labels.filter(label=>label.date===$('date').value))$('hour').add(new Option(`${String(label.hour).padStart(2,'0')}:00`,label.hour));
  if([...$('hour').options].some(option=>option.value===old))$('hour').value=old;
}
async function estimate(){
  const input=selectedValues(),mine=++requestId;if(!input.date){showError('Elige una fecha.');return;}
  if(input.mode==='consulta'&&($('lat').value.trim()===''||$('lon').value.trim()===''||!Number.isFinite(input.lat)||!Number.isFinite(input.lon)||Math.abs(input.lat)>90||Math.abs(input.lon)>180)){showError('Introduce latitud y longitud válidas.');return;}
  try{const response=await fetch('/api/estimate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)});const data=await response.json();if(mine!==requestId)return;if(!response.ok)throw Error(data.error);lastResult=data;selectedPoint={lat:data.point.lat,lon:data.point.lon};$('availability').textContent=appInfo.demo?`${data.available_count}/32 con valor · vacío = falta · 0 = valor`:`${data.available_count} de 32 estaciones con medición en esta etiqueta publicada. La fecha seleccionable no garantiza soporte para estimar.`;if(input.mode==='consulta')$('municipality').value=data.point.municipalities[0]?.id||'';renderResult(data);if(input.mode==='evaluacion')fitStationAndDonors();else draw();}
  catch(e){if(mine===requestId)showError(e.message);}
}
function showError(message){$('results').innerHTML=`<div class="section-head"><span class="step">03</span><h2>Resultado</h2></div><p class="status warn">${esc(message)}</p>`;}
function renderResult(data){
  const r=data.result,point=data.point,city=point.municipalities.map(m=>m.name).join(' · ');
  let status='';if(data.territory==='fuera_de_ZMVM')status='<span class="status out">Fuera del territorio · fuera del alcance</span>';
  else if(r.emit)status='<span class="status ok">Soporte interior · estimación emitida</span>';
  else status=`<span class="status warn">Abstención: ${esc(reason(r.state))}</span>`;
  let html=`<div class="section-head"><span class="step">03</span><h2>Resultado en la coordenada</h2></div><p class="point-line">${appInfo.demo?'Caso ficticio':'Soporte de la hora seleccionada'}: ${esc(selectedValues().date)} ${String(selectedValues().hour).padStart(2,'0')}:00.${appInfo.demo?'':' El resumen mensual y anual está en Soporte territorial.'}</p><div class="result-top">${status}</div>`;
  if(appInfo.demo){$('donor-key').hidden=r.selected.length===0;$('donor-key').innerHTML=`<strong>Donantes más cercanos</strong><div class="donor-list">${r.selected.map((d,i)=>`<span><b>${i+1}</b>${esc(d.code)}</span>`).join('')}</div>`;}
  html+=`<p class="point-line"><strong>${data.mode==='evaluacion'?'Estación '+esc(data.target):'Punto seleccionado'}:</strong> ${fmt(point.lat,7)}, ${fmt(point.lon,7)} · ${city?esc(city)+(appInfo.demo?' (mapa 2025)':''):appInfo.demo?'fuera de las 84 demarcaciones mostradas':'fuera de las 84 demarcaciones'}</p>`;
  if(point.municipalities.length>1)html+='<p class="point-line">Punto en frontera compartida; se muestran todas las demarcaciones que lo cubren.</p>';
  if(data.territory==='fuera_de_ZMVM')html+='<p class="point-line">No se calcula NN ni IDW fuera del territorio del paquete.</p>';
  if(data.territory==='externa_objetivo')html+='<p class="point-line">Estación externa a las 84 demarcaciones: se conserva su evaluación retenida según la red anual fijada.</p>';
  else if(data.territory!=='fuera_de_ZMVM'){
    if(r.emit){html+=`<div class="estimate-grid"><div class="estimate-card"><small>Vecino más cercano · ${esc(r.neighbor)}</small><strong>${ppm(r.nn_ppm)}</strong><span>${data.mode==='consulta'?'Estimación exploratoria; error desconocido':errorText(data.errors.NN)}</span></div><div class="estimate-card"><small>IDW p=2</small><strong>${ppm(r.idw_ppm)}</strong><span>${data.mode==='consulta'?'Estimación exploratoria; error desconocido':errorText(data.errors.IDW)}</span></div></div>`;}
    else html+=`<p class="point-line">Los cinco más cercanos disponibles no permiten emitir. Ambos modelos se abstienen aunque exista ${appInfo.demo?'valor':'observación'} del objetivo.</p>`;
    if(data.mode==='evaluacion')html+=`<p class="point-line"><strong>${appInfo.demo?'Referencia ficticia':'Observación objetivo'} (sólo para contraste):</strong> ${ppm(data.reference)}${data.reference==null?' · sin error para esta etiqueta':''}</p>`;
    html+=`<h3 class="details-title">Donantes (estaciones utilizadas) ${r.selected.length}/5 · ${r.available_ranked.length} disponibles para ordenar</h3><div class="table-scroll"><table class="data-table"><thead><tr><th>#</th><th>Estación</th><th>O₃ observado</th><th>Distancia</th><th>Peso IDW</th><th>Peso NN</th></tr></thead><tbody>`;
    if(appInfo.demo)html=html.replace('O₃ observado','O₃ sintético');
    r.selected.forEach((d,i)=>html+=`<tr><td>${i+1}</td><td><strong>${esc(d.code)}</strong></td><td>${ppm(d.value_ppm)}</td><td>${fmt(d.distance_m/1000,3)} km</td><td>${d.weight_idw==null?'—':fmt(d.weight_idw,6)}</td><td>${d.weight_nn==null?'—':fmt(d.weight_nn,0)}</td></tr>`);
    html+='</tbody></table></div>';
    if(!appInfo.demo)html+=`<p class="point-line">Orden por distancia sin redondear; empate ≤10⁻⁶ m por código. Margen al soporte: ${r.margin_m==null?'—':fmt(r.margin_m,2)+' m'}. Distancia cero usa la regla fijada. Soporte geométrico no garantiza precisión.</p>`;
  }
  html+=`<h3 class="details-title">${appInfo.demo?'Valores sintéticos':'Mediciones'} en la hora seleccionada</h3><div class="measurements">`;
  Object.entries(data.measurements).forEach(([code,value])=>html+=`<span class="measurement ${value==null?'missing':''} ${data.mode==='evaluacion'&&code===data.target?'target':''}"><strong>${esc(code)}</strong> ${ppm(value)}</span>`);
  html+='</div>';
  if(!appInfo.demo)html+='<p class="point-line">En modo retenido, el valor observado del objetivo se excluye por identidad antes de ordenar donantes y sólo sirve para calcular error cuando existe referencia y emisión.</p>';
  $('results').innerHTML=html;
}
function reason(state){return ({donantes_disponibles_menor_k:'menos de cinco donantes disponibles',sin_geometria_suficiente:'geometría insuficiente',borde:'punto en el borde del soporte',exterior:'punto exterior al soporte'})[state]||state;}
function errorText(v){return v==null?`Sin error: ${appInfo.demo?'referencia':'observación objetivo'} faltante`:`Error de esta estación y hora: ${v>=0?'+':''}${fmt(v,6)} ppm`;}
function metricTable(rows,coverage){const byKey=new Map(coverage.map(c=>[`${c.periodo}|${c.objetivo_uid}`,c]));let html='<div class="table-scroll"><table class="data-table"><thead><tr><th>Periodo</th><th>Estación</th><th>Modelo</th><th>n</th><th>Cobertura emisión</th><th>Cobertura evaluable</th><th>MAE ppm</th><th>RMSE ppm</th><th>Sesgo ppm</th></tr></thead><tbody>';for(const r of rows){const c=byKey.get(`${r.periodo}|${r.objetivo_uid}`);html+=`<tr class="${Number(r.n)===0?'no-eval':''}"><td>${esc(r.periodo)}</td><td><strong>${esc(r.codigo)}</strong></td><td>${esc(r.modelo)}</td><td>${esc(r.n)}</td><td>${fmt(c?.cobertura_emision_pct,2)} %</td><td>${fmt(c?.cobertura_evaluable_pct,2)} %</td><td>${fmt(r.MAE_ppm,6)}</td><td>${fmt(r.RMSE_ppm,6)}</td><td>${fmt(r.sesgo_ppm,6)}</td></tr>`;}return html+'</tbody></table></div>';}
function summaries(summary){let html='<div class="table-scroll"><table class="data-table"><thead><tr><th>Periodo</th><th>Modelo</th><th>Agregación</th><th>Estaciones con n&gt;0</th><th>n agrupado</th><th>MAE ppm</th><th>RMSE ppm</th><th>Sesgo ppm</th></tr></thead><tbody>';for(const [period,label] of [['anual','Año 2023'],['julio_inspeccionado','1–14 julio'],['resto_ano','Resto del año']])for(const model of ['NN','IDW_p2']){const block=period==='anual'?summary.anual[model]:summary.periodos[period][model];for(const [key,name] of [['peso_igual_estacion','Igual peso entre estaciones evaluables'],['agrupado_por_observaciones','Agrupado por observaciones']]){const v=block[key],m=v.metricas||v;html+=`<tr><td>${label}</td><td>${model}</td><td>${name}</td><td>${key==='peso_igual_estacion'?v.estaciones_evaluables:'—'}</td><td>${v.n??'—'}</td><td>${fmt(m.MAE_ppm,6)}</td><td>${fmt(m.RMSE_ppm,6)}</td><td>${fmt(m.sesgo_ppm,6)}</td></tr>`;}}return html+'</tbody></table></div>';}
function renderMetrics(data){const noEval=data.summary.anual.NN.peso_igual_estacion.estaciones_sin_evaluacion_uid.map(uid=>data.stations.find(s=>s.uid===uid).code);let html=`<h3>Nueve estaciones sin evaluación anual (n=0)</h3><p class="no-eval-list">${noEval.map(esc).join(' · ')}</p><p>Sus errores quedan vacíos, nunca en cero. AJM es la excepción al menor MAE anual de IDW: NN 0.010909 e IDW 0.011257 ppm.</p><h3>Resúmenes por periodo y forma de agrupar</h3>${summaries(data.summary)}<p>El promedio de las 32 estaciones no está definido: sólo 23 tienen n&gt;0. El RMSE de igual peso es la media de RMSE por estación; el agrupado usa todos los errores. Los grupos de julio y del resto tienen integrantes distintos.</p><h3>Métricas por estación · año</h3>${metricTable(data.metrics.anual,data.coverage.anual)}<h3>Métricas por estación · mes</h3><label>Mes <select id="metrics-month"></select></label><div id="monthly-table"></div><h3>Estaciones por antecedente y resto</h3><label>Periodo <select id="metrics-period"><option value="julio_inspeccionado">1–14 julio: antecedente inspeccionado</option><option value="resto_ano">Resto del año</option></select></label><div id="period-table"></div><p>Cobertura evaluable = emisión con referencia / etiquetas del periodo. La cobertura de emisión puede ser mayor cuando falta referencia. Estas métricas no ofrecen un intervalo de incertidumbre para una coordenada nueva.</p>`;$('metrics-content').innerHTML=html;for(let m=1;m<=12;m++)$('metrics-month').add(new Option(`2023-${String(m).padStart(2,'0')}`,`2023-${String(m).padStart(2,'0')}`));$('metrics-month').value='2023-07';$('metrics-month').onchange=()=>{$('monthly-table').innerHTML=metricTable(data.metrics.mensual.filter(r=>r.periodo===$('metrics-month').value),data.coverage.mensual);};$('metrics-period').onchange=()=>{$('period-table').innerHTML=metricTable(data.metrics.periodos.filter(r=>r.periodo===$('metrics-period').value),data.coverage.periodos);};$('metrics-month').onchange();$('metrics-period').onchange();}
async function start(){
  try{appInfo=await fetch('/api/info').then(r=>r.json());
    if(appInfo.demo){
      document.title='AirGeoMX · Demo · datos sintéticos';
      document.querySelector('.topbar div span:last-child').textContent='O₃ · ZMVM';
      document.querySelector('.local-badge').textContent='Demo · datos sintéticos';
      $('date-label').textContent='Fecha ficticia';$('hour-label').textContent='Hora ficticia';
      $('heldout-copy').textContent='Comparar con referencia ficticia';
      $('intro-eyebrow').textContent='15 JULIO 2023 · TRES HORAS FICTICIAS';
      $('intro-title').textContent='Explora una estimación de O₃.';
      $('intro-copy').textContent='Valores sintéticos, nunca mediciones. Consulta un punto o retén una estación sobre el mapa de la ZMVM.';
      $('tab-support').hidden=true;$('tab-metrics').hidden=true;
      document.querySelector('.map-panel h2').textContent='ZMVM y estaciones';
      $('heldout-note').textContent='El valor ficticio del objetivo se excluye antes de ordenar donantes y se usa sólo para el contraste.';
      $('date').min=appInfo.labels[0].date;$('date').max=appInfo.labels.at(-1).date;$('date').value=appInfo.labels[0].date;
    }else{for(let h=0;h<24;h++)$('hour').add(new Option(`${String(h).padStart(2,'0')}:00`,h));
      for(let m=1;m<=12;m++)$('support-period').add(new Option(`2023-${String(m).padStart(2,'0')}`,`2023-${String(m).padStart(2,'0')}`));}
    const map=await fetch('/api/map').then(r=>r.json());mapData=map;
    for(const m of [...map.municipalities].sort((a,b)=>a.name.localeCompare(b.name,'es')))$('municipality').add(new Option(`${m.name} (${m.id})`,m.id));
    for(const s of [...map.stations].sort((a,b)=>a.code.localeCompare(b.code)))$('target').add(new Option(`${s.code} · ${s.name}${s.external?' · externa':''}`,s.code));$('target').value='MER';
    if(appInfo.demo){setDemoHours();}else{$('date').value='2023-07-15';}
    initMap();supportCanvas=$('support-map');supportCtx=supportCanvas.getContext('2d');
    if(appInfo.demo){await estimate();}else{const metrics=await fetch('/api/metrics').then(r=>r.json());renderMetrics(metrics);await Promise.all([estimate(),loadSupport()]);}
  }catch(e){showError('No se pudieron cargar los datos locales: '+e.message);}
  for(const input of document.querySelectorAll('input[name="mode"]'))input.addEventListener('change',()=>{const mode=input.value;if(!input.checked)return;$('point-controls').hidden=mode!=='consulta';$('station-controls').hidden=mode!=='evaluacion';estimate();});
  $('estimate').onclick=estimate;$('evaluate').onclick=estimate;$('date').onchange=()=>{if(appInfo.demo)setDemoHours();estimate();};$('hour').onchange=estimate;$('target').onchange=estimate;
  $('municipality').onchange=()=>{const m=mapData.municipalities.find(m=>m.id===$('municipality').value);if(m){const b=m.bbox;center=world((b[0]+b[2])/2,(b[1]+b[3])/2);zoom=Math.max(1,Math.min(8,Math.min(rect.width/((b[2]-b[0])*COS+0.03),rect.height/(b[3]-b[1]+0.03))/scale));}else setupView();draw();};
  $('tab-map').onclick=()=>showTab('map');$('tab-support').onclick=()=>showTab('support');$('tab-metrics').onclick=()=>showTab('metrics');
  $('support-period').onchange=loadSupport;
  $('support-find').onclick=()=>chooseSupportPoint($('support-point-id').value.trim().toUpperCase());
  $('support-point-id').onkeydown=e=>{if(e.key==='Enter')chooseSupportPoint(e.target.value.trim().toUpperCase());};
  $('support-consult').onclick=()=>{const p=supportData?.points.find(p=>p.id===selectedSupportId);if(!p)return;$('lat').value=p.lat.toFixed(9);$('lon').value=p.lon.toFixed(9);document.querySelector('input[name="mode"][value="consulta"]').checked=true;$('point-controls').hidden=false;$('station-controls').hidden=true;showTab('map');estimate();};
  supportCanvas.addEventListener('pointermove',e=>{const r=supportCanvas.getBoundingClientRect(),p=nearestSupportPoint(e.clientX-r.left,e.clientY-r.top),tip=$('support-tooltip');if(!p){tip.hidden=true;return;}tip.textContent=`${p.id} · ${p.support_hours}/${supportData.hours} etiquetas · ${p.support_pct.toFixed(2)} %`;tip.style.left=Math.min(e.clientX-r.left+12,r.width-220)+'px';tip.style.top=Math.min(e.clientY-r.top+12,r.height-35)+'px';tip.hidden=false;});
  supportCanvas.addEventListener('pointerleave',()=>{$('support-tooltip').hidden=true;});
  supportCanvas.addEventListener('click',e=>{const r=supportCanvas.getBoundingClientRect(),p=nearestSupportPoint(e.clientX-r.left,e.clientY-r.top);if(p)chooseSupportPoint(p.id);});
  window.addEventListener('resize',supportResize);
}
document.addEventListener('DOMContentLoaded',start);

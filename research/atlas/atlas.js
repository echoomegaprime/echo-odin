import {streets as installStreets} from './streets.js'
import {Points,PointsMaterial,BufferGeometry,Vector3,Color,Float32BufferAttribute} from 'three'
const catalog={
 ground:['Ground & ionosphere','#af98ff'],motion:['GNSS · delayed','#f6a9ba'],soil:['Soil moisture','#adcc78'],
 worldair:['Global air sample','#54a6ff'],worldsea:['Ship weather','#43d2cd'],
 air:['Planes','#6fdcff'],sea:['Ships','#60efbc'],fire:['Fires','#ff894d'],
 cam:['Cameras','#d8a7ff'],field:['Electric field','#ffda62'],quake:['Quakes','#ff8299']
}
const fmt=t=>new Date(t*1000).toISOString().slice(5,16).replace('T',' ')+' UTC'
const now=()=>Math.floor(Date.now()/1000)
const rad=Math.PI/180
const add=(parent,tag,text='')=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e}
function link(parent,url,title){
 if(!url?.startsWith('https://'))return
 const a=add(parent,'a',title+' ↗ ');a.href=url;a.target='_blank';a.rel='noopener noreferrer'
}
async function get(file){
 const r=await fetch('/globe/atlas/'+file+'.json',{cache:'no-store',signal:AbortSignal.timeout(22000)})
 if(!r.ok)throw Error()
 return r.json()
}
export function atlas(g){
 if(!g?.scene||g.mode!=='full'||!document.querySelector('#jump'))return
 add(document.head,'style',`
 #jump #atlasOpen{cursor:pointer;border:1px solid #386d79;border-radius:12px;background:#102933;color:#a4f9de;font:inherit;padding:3px 9px}
 #atlasOpen[aria-expanded=true]{box-shadow:0 0 0 1px #5aecca}
 @media(max-width:465px){#jump b{display:none}}
 #atlasBox{position:fixed;right:10px;top:44px;z-index:220000;box-sizing:border-box;width:min(336px,calc(100vw - 20px));border-radius:15px;background:#061321fa;color:#dfedf9;border:1px solid #315161;box-shadow:0 8px 48px #0008;font:13px/1.45 system-ui;overflow-wrap:anywhere}
 #atlasBox header{display:flex;align-items:center;padding:10px;gap:6px}
 #atlasBox header b{flex:1;color:#85e9da;letter-spacing:1px;font-size:12px}
 #atlasBox section{max-height:calc(85dvh - 90px);overflow:auto;overscroll-behavior:contain;padding:0 12px 12px}
 #atlasBox :is(button,input){box-sizing:border-box;border:1px solid #335267;border-radius:8px;background:#0d2033;color:#e7f6ff;font:inherit;padding:6px 8px}
 #atlasBox button{cursor:pointer}#atlasBox button:hover{background:#19394b}
 #atlasBox button[aria-pressed=true]{border-color:var(--tone);background:#173041;color:var(--tone)}
 #atlasBox :is(input,article button){width:100%;accent-color:#74e5cc}
 #atlasBox article button{text-align:left;margin:2px 0}
 #atlasBox nav{display:grid;grid-template-columns:1fr 1fr;gap:5px}
 #atlasBox nav button{text-align:left}
 #atlasBox small{display:block;font-size:11.5px;color:#aec5da;margin:5px 0}
 #atlasBox p{margin:6px 0}
 #atlasBox :is(a,summary){color:#87dccf;cursor:pointer}
 #atlasBox details{padding-top:6px;border-top:1px solid #244055;margin-top:7px}
 #atlasBox output{display:block;color:#ffce86;margin-top:7px}
 #atlasBox aside:not(:empty){margin:6px 0;border-left:2px solid #7ce3cb;padding:6px 10px;background:#10283c}
 #atlasBox input[type=range]{padding:0;margin:5px 0}
 @media(max-width:600px){#atlasBox section{max-height:46dvh}}
 `)
 const open=add(document.querySelector('#jump'),'button','Layers');open.id='atlasOpen'
 const panel=add(document.body,'div');panel.id='atlasBox';panel.hidden=true
 const bar=add(panel,'header'),title=add(bar,'b','EARTH  /  LAYERS')
 const fold=add(bar,'button','Fold'),off=add(bar,'button','Clear'),hide=add(bar,'button','Close')
 const body=add(panel,'section'),buttons=add(body,'nav')
 const shortcuts=add(body,'div');shortcuts.style.cssText='display:flex;gap:4px;margin:7px 0;flex-wrap:wrap'
 const enter=installStreets(g)
 add(shortcuts,'button','Zoom to streets').onclick=()=>{
  const p=g.camera.position.clone().normalize()
  enter(Math.asin(p.y)/rad,Math.atan2(p.x,p.z)/rad)
 }
 const trial=add(shortcuts,'a','Bell trial ↗');trial.href='/globe/watch/#challenger'
 const streets=add(body,'div')
 function street(lat,lon){
  streets.replaceChildren()
  lat=Math.max(-85,Math.min(85,lat));const point=lat.toFixed(6)+','+lon.toFixed(6)
  const leave=add(streets,'button','Close street map');leave.onclick=()=>streets.replaceChildren()
  const map=add(streets,'iframe');map.title='Street map · '+point
  map.style.cssText='width:100%;height:260px;display:block;border:none;margin:6px 0'
  map.src='https://www.openstreetmap.org/export/embed.html?bbox='+[lon-.004,lat-.003,lon+.004,lat+.003].join(',')+'&layer=mapnik&marker='+point
  add(streets,'small','Pinned '+point+' · zoom and pan inside the map')
  link(streets,'https://earth.google.com/web/@'+point+',0a,650d,35y,0h,0t,0r','Google Earth')
  link(streets,'https://www.google.com/maps/@?api=1&map_action=pano&viewpoint='+point,'Street View')
  link(streets,'https://www.google.com/maps/@?api=1&map_action=map&center='+point+'&zoom=19&basemap=satellite','Satellite')
  body.scrollTop=0
 }
 add(shortcuts,'button','Street map').onclick=()=>{
  const p=g.camera.position.clone().normalize()
  street(Math.asin(p.y)/rad,Math.atan2(p.x,p.z)/rad)
 }
 async function town(city){
  stop();display(true);cursor=null;follow=null;streets.replaceChildren()
  search.value=city+' area';active.add('cam');controls.cam.setAttribute('aria-pressed','true')
  await update(true)
  const row=maps.cam?.rows.find(x=>x[2].startsWith(city+' area'))
  if(row)focus('cam',row)
  else add(card,'small','No online '+city+' cameras in the latest directory.')
 }
 for(const city of ['Midland','Odessa'])add(shortcuts,'button',city).onclick=()=>town(city)
 async function snapshot(url,box){
  box.textContent='Checking TxDOT…'
  try{
   const r=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(15000)})
   if(!r.ok||!r.headers.get('Content-Type')?.startsWith('image/jpeg'))throw Error()
   const src=URL.createObjectURL(await r.blob())
   box.replaceChildren()
   const img=add(box,'img');img.alt='TxDOT roadway snapshot';img.style.cssText='display:block;width:100%;margin:6px 0'
   img.onload=img.onerror=()=>URL.revokeObjectURL(src);img.src=src
   add(box,'small','TxDOT frame · '+(r.headers.get('X-TxDOT-Time')||'time unknown')+' Central · may be delayed')
  }catch{box.textContent='Snapshot unavailable. Check the TxDOT directory.'}
 }
 const clock=add(body,'output'),slider=add(body,'input')
 slider.type='range';slider.min=0;slider.step=1;slider.setAttribute('aria-label','Observation time')
 const play=add(body,'button','▶ Replay'),latest=add(body,'button','Latest'),refresh=add(body,'button','Refresh')
 const jumps=add(body,'div')
 for(const h of [1,6,24,72,168]){
  const b=add(jumps,'button',h<24?'−'+h+'h':'−'+h/24+'d')
  b.onclick=()=>{stop();cursor=times.findLast(t=>t<=now()-h*3600)??times[0]??null;update()}
 }
 for(const dir of [-1,1]){
  const b=add(jumps,'button',dir<0?'Previous':'Next')
  b.onclick=()=>{stop();const i=Math.max(0,Math.min(times.length-1,+slider.value+dir));cursor=times[i]??null;update()}
 }
 const note=add(body,'small'),card=add(body,'aside'),search=add(body,'input')
 search.placeholder='Search enabled layers';search.setAttribute('aria-label',search.placeholder)
 const results=add(body,'article'),sources=add(body,'div')
 let follow=null
 const active=new Set(),maps={},controls={},meta={},cache=new Map()
 let cursor=null,times=[],timer,pass=0,loading=false
 const display=show=>{panel.hidden=!show;open.setAttribute('aria-expanded',String(show));if(show){body.hidden=false;fold.textContent='Fold'}}
 display(false)
 open.onclick=()=>display(panel.hidden||body.hidden)
 hide.onclick=()=>display(false)
 fold.onclick=()=>{body.hidden=!body.hidden;fold.textContent=body.hidden?'Open':'Fold'}
 function stop(){clearInterval(timer);timer=null;play.textContent='▶ Replay'}
 function clear(k){
  const m=maps[k];if(!m)return
  g.scene.remove(m.points);m.points.geometry.dispose();m.points.material.dispose();delete maps[k]
 }
 function render(k,d,rows){
  clear(k)
  const xyz=[],colors=[],base=new Color(catalog[k][1]),hot=new Color('#ff466b')
  for(const [lat,lon,label] of rows){
   const c=Math.cos(lat*rad)
   xyz.push(1.008*c*Math.sin(lon*rad),1.008*Math.sin(lat*rad),1.008*c*Math.cos(lon*rad))
   const c1=k==='field'?base.clone().lerp(hot,Math.min(1,parseFloat(label)/10)):base;colors.push(c1.r,c1.g,c1.b)
  }
  const geo=new BufferGeometry()
  geo.setAttribute('position',new Float32BufferAttribute(xyz,3))
  geo.setAttribute('color',new Float32BufferAttribute(colors,3))
  const points=new Points(geo,new PointsMaterial({size:k==='fire'?3:k==='field'?3:5,sizeAttenuation:false,vertexColors:true,transparent:true,opacity:k==='field'?.55:.95,depthWrite:false}))
  points.name='Atlas '+k;g.scene.add(points)
  maps[k]={rows,points,d}
 }
 function focus(k,row,automatic=false){
  if(!automatic){display(true);follow=null}
  card.replaceChildren()
  const [lat,lon,name,detail,t,url]=row
  add(card,'b',name);add(card,'p',detail);add(card,'small',lat.toFixed(3)+'°, '+lon.toFixed(3)+'° · '+fmt(t))
  if(!automatic&&streets.childElementCount)street(lat,lon)
  add(card,'button','Zoom to streets here').onclick=()=>enter(lat,lon)
  add(card,'button','Street map here').onclick=()=>street(lat,lon)
  if(k==='cam'&&cursor!==null)add(card,'small','Historical directory only. No archived imagery.')
  else if(k==='cam'&&url?.startsWith('https://odinthor.echo-op.com/globe/permian/')){
   const box=add(card,'div');snapshot(url,box)
   add(card,'button','Refresh image').onclick=()=>snapshot(url,box)
   link(card,url,'Full image');link(card,'https://its.txdot.gov/its/District/ODA/cameras','TxDOT')
  }
  else if(k!=='sea')link(card,url,k==='cam'?'Open latest image · frame age varies':'Source')
  if(k==='air'||k==='sea'){
   const track=add(card,'button',follow?'Stop following':'Follow reports')
   track.onclick=()=>{
    follow=follow?null:{k,name,at:t}
    track.textContent=follow?'Stop following':'Follow reports'
   }
   add(card,'small','By reported '+(k==='air'?'callsign':'vessel name')+' · stops on missing or ambiguous match')
  }
  if(!automatic||follow.at!==t){
   g.flyTo(lat,lon,Math.max(1.28,g.fitDistance()*.39))
   if(follow)follow.at=t
  }
  body.scrollTop=0
 }
 function list(){
  results.replaceChildren()
  const q=search.value.toLowerCase().trim()
  let count=0
  for(const k of active){
   let shown=0
   for(const row of maps[k]?.rows||[]){
    if(q&&!(row[2]+' '+row[3]).toLowerCase().includes(q))continue
    add(results,'button',catalog[k][0]+' · '+row[2]).onclick=()=>focus(k,row)
    if(++count>=(q?60:12))return
    if(++shown>=(q?50:1))break
   }
  }
  if(q&&!count)add(results,'small','No matching reports in this frame.')
 }
 search.oninput=list
 const original=g.pick.bind(g)
 g.pick=(x,y,touch)=>{
  const rect=g.canvas.getBoundingClientRect(),v=new Vector3(),cam=g.camera.position
  let pick,dist=touch?324:81
  for(const [k,m] of Object.entries(maps)){
   const attr=m.points.geometry.attributes.position
   for(let i=0;i<attr.count;i++){
    v.fromBufferAttribute(attr,i);if(v.dot(cam)<1.016)continue
    v.project(g.camera)
    const sq=((v.x+1)*rect.width/2-x)**2+((1-v.y)*rect.height/2-y)**2
    if(sq<dist){dist=sq;pick=[k,m.rows[i]]}
   }
  }
  if(pick)focus(...pick);else original(x,y,touch)
 }

 async function update(reload=false){
  const seq=++pass
  loading=true;if(!reload||cursor!==null||follow)card.replaceChildren()
  if(reload)await Promise.all([...active].map(async k=>{
   try{const m=await get(k);if(seq===pass)meta[k]=m}catch{if(seq===pass)delete meta[k]}
  }))
  if(pass!==seq)return
  times=[...new Set([...active].flatMap(k=>meta[k]?.frames||[]))].sort((a,b)=>a-b)
  if(!times.length)cursor=null
  slider.max=Math.max(0,times.length-1);slider.value=cursor===null?slider.max:Math.max(0,times.findLastIndex(t=>t<=cursor))
  jumps.hidden=times.length<2
  slider.disabled=play.disabled=times.length<2
  title.textContent=cursor===null?'EARTH  /  LAYERS':'EARTH  /  REPLAY'
  open.textContent=cursor===null?(active.size?'Layers '+active.size:'Layers'):'Replay'
  clock.textContent=cursor===null?'Latest reported positions':'Replay · '+fmt(cursor)
  note.textContent=active.size?'Select a marker or result to zoom. '+times.length+' saved times. Earliest '+(times.length?fmt(times[0]):'unavailable')+'. Up to 7 days, sampled every 15 min after day one and hourly after day three. Jumps stop at the oldest frame. Replay changes these layers only. Other Earth overlays remain on their own clocks.':'Choose layers above. Each source has its own coverage and reporting delay.'
  sources.replaceChildren();results.replaceChildren()
  await Promise.all([...active].map(async k=>{
   const m=meta[k],box=add(sources,'details'),summary=add(box,'summary',catalog[k][0]+' · loading…')
   const t=cursor??now(),frame=m?.frames.findLast(s=>s<=t)
   const fail=reason=>{clear(k);summary.textContent=catalog[k][0]+' · '+reason;controls[k].textContent='● '+catalog[k][0]+' —'}
   if(!frame)return fail(cursor!==null?'no frame yet':'feed unavailable')
   if(maps[k]?.d.at!==frame)clear(k)
   const id=k+'-'+frame
   try{
    const d=cache.get(id)||await get(id)
    if(seq!==pass)return
    if(d.key!==k||d.at!==frame)throw Error()
    cache.set(id,d);if(cache.size>14)cache.delete(cache.keys().next().value)
    const rows=d.rows.filter(r=>r[4]<=t&&t-r[4]<=m.limit)
    link(box,d.url,d.source)
    if(k==='cam')link(box,'https://its.txdot.gov/its/District/ODA/cameras','TxDOT')
    if(k==='air'||k==='worldair'){
     link(box,'https://opendatacommons.org/licenses/odbl/1-0/','License')
     link(box,location.origin+'/globe/atlas/'+id+'.json','Filtered data')
    }
    if(k==='sea')link(box,'https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')
    add(box,'small',d.coverage);if(k==='field')add(box,'small','Yellow to pink · 0 to ≥10 mV/km')
    add(box,'small','Frame '+fmt(frame)+' · latest record '+fmt(d.latest))
    if(!rows.length)return fail('expired records')
    const stale=cursor===null&&(m.error||t-m.checked>m.interval+150||t-frame>m.interval+180)
    summary.textContent=catalog[k][0]+' · '+(stale?'delayed · ':'')+fmt(frame)
    controls[k].textContent='● '+catalog[k][0]+' '+rows.length.toLocaleString()
    box.open=stale||active.size===1
    if(maps[k]?.d!==d||maps[k].rows.length!==rows.length)render(k,d,rows)
   }catch{if(seq===pass)fail('frame unavailable')}
  }))
  if(seq===pass){
   if(follow){
    const matches=maps[follow.k]?.rows.filter(r=>r[2]===follow.name)||[]
    if(matches.length===1)focus(follow.k,matches[0],true)
    else{follow=null;add(card,'small','Following stopped · no unique report')}
   }
   list();loading=false
  }
 }
 for(const [k,[name,tone]] of Object.entries(catalog)){
  const b=add(buttons,'button','● '+name);controls[k]=b
  b.style.setProperty('--tone',tone);b.setAttribute('aria-pressed','false');b.dataset.atlas=k
  b.onclick=()=>{
   stop()
   card.replaceChildren();if(active.has(k)){active.delete(k);clear(k);b.textContent='● '+name}
   else active.add(k)
   b.setAttribute('aria-pressed',String(active.has(k)))
   update(true)
  }
 }
 off.onclick=()=>{
  stop();cursor=null;follow=null
  for(const k of active){clear(k);controls[k].setAttribute('aria-pressed','false');controls[k].textContent='● '+catalog[k][0]}
  active.clear();search.value='';streets.replaceChildren();card.replaceChildren();update()
 }
 latest.onclick=()=>{stop();cursor=null;update(true)}
 refresh.onclick=()=>update(true)
 slider.oninput=()=>{stop();cursor=times[+slider.value];update()}
 play.onclick=()=>{
  if(timer)return stop()
  const step=()=>{
   if(loading)return
   const i=cursor===null?0:times.findIndex(s=>s>cursor)
   if(i<0)return stop()
   cursor=times[i];update()
  }
  if(cursor===times.at(-1))cursor=null
  play.textContent='Pause';timer=setInterval(step,2000);step()
 }
 setInterval(()=>{if(!loading&&active.size&&cursor===null&&!document.hidden)update(true)},60000)
 document.addEventListener('visibilitychange',()=>{if(document.hidden){stop();if(cursor===null){pass++;loading=false;for(const k of active)clear(k)}}else if(active.size&&cursor===null)update(true)})
 update()
 function route(){
  if(location.hash==='#layers')display(true)
  for(const city of ['Midland','Odessa'])if(location.hash==='#'+city.toLowerCase())town(city)
 }
 window.addEventListener('hashchange',route);route()
}
atlas(window.__odinGlobe)

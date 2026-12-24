import {arc} from './zone-evidence.js'
import {mountWatch} from './watch.js'
import {tracker} from './tracker.js'
import {Group,LineSegments,LineBasicMaterial,BufferGeometry,Vector3} from 'three'
import {normalizeOdinSnapshot,lagMinutes,verdictForLongitude,adjustVerdict} from './model.js'
import {context} from './context.js'
import history from './history.json'
import arrival from './arrival.json'
const source='https://themostunlikely.github.io/gods-eye-view/data/odin.json'
const g=window.__odinGlobe
const add=(p,t,v='')=>{let e=document.createElement(t);e.textContent=v;p.append(e);return e}
const num=(v,n=2)=>Number.isFinite(v)?+v.toFixed(n):'—'
function stamp(t){
 if(!t)return 'time missing'
 let at=Date.parse(/Z$|[+-]\d\d:\d\d$/.test(t)?t:t+'Z')
 if(!Number.isFinite(at))return 'time unknown'
 let age=Math.floor((Date.now()-at)/60000)
 return new Date(at).toISOString().slice(0,16).replace('T',' ')+' UTC'+(age>20?' · stale':age< -2?' · clock mismatch':'')
}
function section(p,title,open=false){
 let e=add(p,'details');add(e,'summary',title);e.open=open;return e
}
async function json(url,optional=false){
 let r=await fetch(url,{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)})
 if(optional&&r.status===404)return null
 if(!r.ok)throw Error(r.status)
 return r.json()
}
function draw(s,d,projection){
 const group=new Group(); group.name='Jason Bell · Odin Grid'
 function lines(name,color,paths){
  const vertices=[]
  for(const path of paths){
   for(let i=1;i<path.length;i++)vertices.push(...arc(path[i-1],path[i]))
  }
  if(!vertices.length)return
  let o=new LineSegments(new BufferGeometry().setFromPoints(vertices),new LineBasicMaterial({color,transparent:true,opacity:.9,depthWrite:false}))
  o.name=name;group.add(o)
 }
 if(projection){
  group.name='Jason Bell · Odin-Thor projection'
  lines('Published paths',0xa5ffca,projection.paths)
  return group
 }
 const meridian=x=>Array.from({length:91},(_,i)=>[x,2*i-90])
 lines('Axis',0x50e3ff,[meridian(s.axisMeridian)])
 lines('Corridor',0xff69cd,[s.directCorridor.lonMin,s.directCorridor.lonMax].map(meridian))
 lines('Zones',0xffd054,s.zones.flatMap(z=>z.polygons.filter(r=>r.length>=3).map(r=>[...r,r[0]])))
 for(let l of s.layers)lines('Depth guide',l.color,[Array.from({length:181},(_,i)=>[i*2-180,-90+l.number*10])])
 function mark(key,col,pts,r){
  lines(key,col,pts.filter(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)).map(p=>Array.from({length:33},(_,i)=>{
   const a=i*Math.PI/16,b=p.lat*Math.PI/180,c=r*Math.PI/180
   const y=Math.asin(Math.sin(b)*Math.cos(c)+Math.cos(b)*Math.sin(c)*Math.cos(a))
   return [p.lon+180/Math.PI*Math.atan2(Math.sin(a)*Math.sin(c)*Math.cos(b),Math.cos(c)-Math.sin(b)*Math.sin(y)),y*180/Math.PI]
  })))
 }
 mark('Known',0xffffff,s.knownPoints,1);mark('Cross',0x50e3ff,s.crossPoints,.9)
 mark('Nodes',0xffe321,s.v2Nodes,1.3);mark('Centres',0xffffff,s.centres,1.8)
 mark('Archived flags',0xff53b8,s.autoImf?.entries.flatMap(e=>e.flagged)||[],3)
 mark('Traffic proxies',0x97bfff,s.movingSensors?.flags||[],.4)
 return group
}
function mount(){
 add(document.head,'style',`
 #jgrid{position:fixed;z-index:190000;left:12px;top:54px;width:min(340px,calc(100vw - 24px));color:#ddecfa;background:#061320f7;border:1px solid #377688;border-radius:14px;font:13px/1.45 system-ui;box-shadow:0 8px 40px #0008}
 #jgrid header{display:flex;gap:8px;align-items:center;padding:10px;color:#7ce8eb}
 #jgrid b{flex:1}#jgrid button,#jgrid select{background:#10283c;border:1px solid #385e77;color:#dff9ff;padding:6px;border-radius:7px;max-width:100%;cursor:pointer}
 #jgrid section{max-height:calc(75dvh - 84px);overflow:auto;padding:0 12px 12px;overscroll-behavior:contain}
 #jgrid details{border-top:1px solid #244152;padding:8px 0}
 #jgrid summary,#jgrid a{color:#8fe4ed;cursor:pointer}#jgrid p{margin:7px 0;overflow-wrap:anywhere;white-space:pre-line}
 #jgrid small{display:block;color:#adc2d6}#jgrid strong{color:#ffce79}#jgrid label{display:inline-block;margin:4px}
 #jgrid select{width:100%;margin:7px 0}#jgrid input{accent-color:#4ee1df}
 `)
 const toggle=add(document.querySelector('.og-layers'),'button','Odin Grid')
 toggle.id='odin-grid-toggle';toggle.setAttribute('aria-pressed','false')
 const panel=add(document.body,'aside');panel.id='jgrid';panel.hidden=true
 const bar=add(panel,'header');add(bar,'b','MODEL 2  /  TAP A ZONE')
 const reload=add(bar,'button','Refresh'),mini=add(bar,'button','Fold'),close=add(bar,'button','Echo')
 const body=add(panel,'section')
 add(body,'strong','Experimental · no public alerts')
 const status=add(body,'p'),flare=add(body,'p')
 const jump=add(document.querySelector('#weather')||document.querySelector('.og-layers'),'button','Odin Grid · flare tracker')
 jump.id='grid-link';document.querySelector('#sourceClock')?.before(jump)
 jump.onclick=()=>{if(panel.hidden)toggle.click();if(body.hidden)mini.click();body.querySelector('details').open=true;body.scrollTop=0}
 const updateTracker=tracker({add,section,body,json,stamp,flare})
 const main=add(body,'div')
 const tests=section(body,'Historical tests · 20 Dec 2026')
 for(let row of [...arrival.rows,...history.rows]){
  add(tests,'strong',row.test);add(tests,'p',row.result);add(tests,'small',row.limits)
 }
 add(body,'small','Jason Bell · Coding Innovator & Designer\nEcho · Builder & Finisher')
 for(let [title,url] of [['Source snapshot',source],['NOAA GOES','https://services.swpc.noaa.gov/json/goes/primary/xray-flares-latest.json'],['Licenses','/globe/odin-notices.txt']]){
  const a=add(body,'a',title+' ↗  ');a.href=url;a.target='_blank';a.rel='noopener noreferrer'
 }
 let group
 function clear(){
  if(group){g.scene.remove(group);for(const x of group.children){x.material.dispose();x.geometry.dispose()}group=null}
 }
 const disabled=new Set(['Archived flags','Traffic proxies'])
 function show(d,s){
  const next=draw(s,d)
  clear();group=next;g.scene.add(group);main.replaceChildren()
  status.textContent='Grid snapshot · '+stamp(d.live.updated_utc)
  const l=d.live,w=s.live,a=s.ground.absorption
  const places=section(main,s.zones.length+' zones · '+s.zones.reduce((v,z)=>v+z.polygons.length,0)+' outlines',true)
  const pick=add(places,'select');pick.setAttribute('aria-label','Focus zone or grid point')
  add(pick,'option','Fly to a zone or grid point…')
  const pts=s.zones.map(z=>{
   let r=z.polygons.reduce((a,b)=>a.length>b.length?a:b),v=new Vector3()
   for(let [x,y] of r){x*=Math.PI/180;y*=Math.PI/180;v.add(new Vector3(Math.cos(y)*Math.sin(x),Math.sin(y),Math.cos(y)*Math.cos(x)))}
   v.normalize();return {name:z.name,lat:Math.asin(v.y)*180/Math.PI,lon:Math.atan2(v.x,v.z)*180/Math.PI}
  }).concat(s.knownPoints,s.crossPoints,s.v2Nodes,s.centres)
  pts.push({name:'Seattle · surface reference',lat:47.6,lon:-122.3})
  for(let p of pts)add(pick,'option',p.name)
  const center=add(places,'button','Inspect globe center')
  center.onclick=()=>{
   const c=g.camera.position.clone().normalize()
   pick.selectedIndex=0
   inspect({lat:Math.asin(c.y)*180/Math.PI,lon:Math.atan2(c.x,c.z)*180/Math.PI})
  }
  let info=add(places,'div')
  pick.onchange=()=>{
   const i=pick.selectedIndex-1
   inspect(pts[i])
   if(i>=0&&i<s.zones.length)api.openGrid(s.zones[i].name)
  }
  function inspect(p){
   info.replaceChildren();if(!p)return
   g.flyTo(p.lat,p.lon,Math.max(1.6,g.fitDistance()*.64))
   let v=verdictForLongitude(p.lon,s.axisMeridian)
   add(info,'p',num(p.lat)+'°, '+num(p.lon)+'° · '+v.verdict+' · '+num(v.deviation)+'° from axis')
   add(info,'small','Direct is within 1.2° longitude of the axis. Grid extends to 10°. Ghost is farther away. These names describe geometry only.')
   let btn=add(info,'button','Check weather & electric field')
   let out=add(info,'div');btn.onclick=()=>{btn.disabled=true;context(out,p.lat,p.lon).catch(()=>out.textContent='Regional data unavailable').finally(()=>btn.disabled=false)}
  }
  add(places,'small','Tap a gold zone or choose its name to compare forecasts and actual events. Cyan marks the axis and pink marks the corridor.')
  const layers=section(places,'Visible layers')
  for(let key of new Set(group.children.map(x=>x.name))){
   let label=add(layers,'label'),check=add(label,'input');check.type='checkbox';check.checked=!disabled.has(key)
   label.append(key)
   check.onchange=()=>{disabled[check.checked?'delete':'add'](key);for(let x of group.children)if(x.name===key)x.visible=check.checked}
   check.onchange()
  }
  add(layers,'small','Schematic depth rings, not measured boundaries · '+s.layers.map(l=>l.minKm+'–'+l.maxKm+' km').join(', '))
  const sw=section(main,'Solar wind & magnetism',true)
  add(sw,'p',(l.wind_source||'Wind')+' · '+num(w.speedKms)+' km/s · '+num(w.density)+' p/cm³ · '+num(l.temperature_k,0)+' K')
  add(sw,'small',stamp(w.densityObservedUtc))
  add(sw,'p','IMF Bt / Bx / By / Bz · '+[l.imf_bt_nt,l.imf_bx_gsm_nt,l.imf_by_gsm_nt,l.imf_bz_nt].map(v=>num(v)).join(' / ')+' nT')
  add(sw,'small',stamp(w.imfObservedUtc))
  add(sw,'p','Kp '+num(w.kp)+' · '+stamp(w.kpObservedUtc))
  add(sw,'p','Nominal L1 transit · '+(w.speedKms>0?num(25000/w.speedKms,1)+' min':'unavailable'))
  add(sw,'small','1.5 million km ÷ wind speed. Plasma transit only. No specific disturbance or arrival confirmed.')
  const ground=section(main,'Ground response & density lag')
  add(ground,'p','1450 / Np · '+num(lagMinutes(w.density),1)+' min · record only')
  add(ground,'p','E '+num(s.ground.telluricMvPerKm)+' mV/km · σ '+num(s.ground.conductivitySPerM,5)+' S/m')
  add(ground,'p',a==null?'Ground inputs missing · no adjustment':'Absorption '+num(a)+' · adjusted lag '+num(w.lagMinutes)+' min · '+adjustVerdict('Direct',a))
  const archive=section(main,'Archived magnetic flags & effects')
  for(let e of s.autoImf?.entries||[]){
   add(archive,'p','Spike '+e.spikeTimeUtc+'\nEstimated arrival '+e.arrivalUtc+'\n'+e.flagged.map(f=>f.zone).join(' · ')+' · '+(e.outcome||'ungraded'))
  }
  add(archive,'small','Pink circles are historical markers only. Traffic proxies · '+(s.movingSensors?.flags?.length??0)+' cells · '+(s.movingSensors?.generatedAt||'no timestamp'))
  for(let [k,title] of Object.entries({shock:'Radio shock',charge_time:'Charge timing',effects_ledger:'Effects',predictions:'Projections',control_intervals:'Controls',research_status:'Research coverage'})){
   add(section(archive,title),'p',JSON.stringify(d[k]??null,null,1))
  }
 }

 let active, drawn, api
 function expand(){
  if(panel.hidden)return
  body.hidden=false;mini.textContent='Fold'
  if(!drawn)api.reload()
  if(!document.hidden)updateTracker()
 }
 mini.onclick=()=>{if(body.hidden)expand();else{body.hidden=true;mini.textContent='Open'}}
 reload.onclick=()=>{api.reload();updateTracker()}
 close.onclick=()=>api.choose('echo',true)
 toggle.onclick=()=>panel.hidden?api.choose('model-2',true,true):close.onclick()
 setInterval(()=>{if(!document.hidden&&!panel.hidden&&!body.hidden)updateTracker()},600000)
 return {
  bind(controls){api=controls},expand,
  sync(id,value){
   if(active===id&&drawn===value)return
   if(active===id&&value?.raw&&drawn?.raw&&JSON.stringify(value.raw)===JSON.stringify(drawn.raw))return
   const switched=id!==active,grid=id==='model-2'
   active=id;drawn=value
   clear();main.replaceChildren()
   panel.hidden=!grid;toggle.classList.toggle('on',grid)
   toggle.setAttribute('aria-pressed',String(grid))
   if(switched){body.hidden=true;mini.textContent='Open'}
   if(!value){status.textContent='No grid data available. Use Refresh to retry.';return}
   if(grid){
    try{show(value.raw,value.grid)}catch{
     clear();main.replaceChildren();status.textContent='Grid unavailable · refresh to retry'
    }
   }else if(id==='odin-thor'){
    group=draw(null,null,value)
    g.scene.add(group)
   }
  }
 }
}
const gridView=g?.scene?mount():null
mountWatch({g,source,json,normalize:normalizeOdinSnapshot,gridView})

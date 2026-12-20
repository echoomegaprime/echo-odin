(()=>{
'use strict'
const $=id=>document.getElementById(id),prefix='odin.safe.',read=k=>{try{return localStorage.getItem(prefix+k)||''}catch{return ''}}
function write(k,v){try{if(v)localStorage.setItem(prefix+k,v);else localStorage.removeItem(prefix+k);return true}catch{return false}}
const places=new Map(),clock=t=>new Date(t).toLocaleTimeString(),rank={Extreme:0,Severe:1,Moderate:2,Minor:3},fresh=r=>r&&navigator.onLine&&Date.now()-r.at<110000&&r.at<=Date.now()+5000
const form=$('placeForm')
function hint(){$('newPlace').open=!places.size}
function persist(){return write('places',places.size?JSON.stringify([...places.values()].map(v=>v.point)):'')}
$('locate').onclick=()=>{
 $('accuracy').textContent='Checking position…'
 if(!navigator.geolocation){$('accuracy').textContent='Enter coordinates manually.';return}
 navigator.geolocation.getCurrentPosition(({coords:c})=>{
 $('north').value=c.latitude.toFixed(4);$('east').value=c.longitude.toFixed(4)
 $('accuracy').textContent='Reported accuracy ±'+Math.round(c.accuracy)+' m. Check the point before saving.'
 },()=>{$('accuracy').textContent='Position unavailable. Enter coordinates manually.'},{timeout:12000})
}
function sms(id,s){$(id).href='sms:?body='+encodeURIComponent(s)}
sms('safe','I’m safe. Please reply with your status.');sms('help','Please check in with me as soon as possible.')
$('meeting').value=read('plan')
function plan(s){$('planState').textContent=write('plan',s)?(s?'Saved on this device':'Plan erased'):'Storage unavailable'}
$('savePlan').onclick=()=>plan($('meeting').value.trim())
$('clearPlan').onclick=()=>{$('meeting').value='';plan('')}
let sw=null,notify=false
async function prepare(){
 try{
 if(!('serviceWorker' in navigator))throw Error()
 await navigator.serviceWorker.register('./offline.js',{scope:'./'})
 sw=await navigator.serviceWorker.ready
 if(!navigator.serviceWorker.controller)await new Promise(resolve=>navigator.serviceWorker.addEventListener("controllerchange",resolve,{once:true}))
 $('offlineState').textContent='Offline page ready. Only the page and local plan are saved for offline use. Open this Watch page once online on each device.'
 }catch{$('offlineState').textContent='Offline access unavailable.'}
}
prepare()
const speech='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window
$('speak').disabled=!speech
$('speak').onchange=()=>{if(!$('speak').checked)speechSynthesis.cancel();else current()}
$('enableAlerts').onclick=async()=>{
 try{
 notify=!notify&&(await Notification.requestPermission())==='granted'
 if(notify)current()
 $('enableAlerts').textContent=notify?'Disable browser notices':'Enable browser notices'
 $('delivery').textContent=notify?'Enabled for this page session.':'Browser notices off.'
 }catch{$('delivery').textContent='Browser notices unavailable.'}
}
function current(){for(const v of places.values())if(fresh(v))for(const a of v.rows)if(rank[a.severity]<2)tell(v,a)}
const delivered=new Map()
async function tell(v,a){
 const msg=a.event+' · '+v.point.name,k=v.key+'|'+a.id
 if(delivered.has(k)||!(notify||$('speak').checked)||!fresh(v)||a.end<=Date.now())return
 delivered.set(k,a.end)
 try{
 if($('speak').checked&&speech)speechSynthesis.speak(new SpeechSynthesisUtterance('National Weather Service. '+msg+'. Check official instructions.'))
 if(notify){
 const opts={body:'Open Watch for official instructions.',tag:a.id,timestamp:a.sent}
 let accepted=false
 if(sw)try{await sw.showNotification(msg,opts);accepted=true}catch{}
 if(!accepted){
 if(Notification.permission!=='granted')throw Error()
 const n=new Notification(msg,opts)
 n.onclick=()=>{window.focus();v.body.scrollIntoView();n.close()}
 n.onerror=()=>{$('activity').textContent='Browser notice failed. Check official sources.'}
 n.onshow=()=>{$('activity').textContent='Browser displayed a notice at '+clock(Date.now())+'. Receipt unconfirmed.'}
 }

 }
 $('activity').textContent='Requested at '+clock(Date.now())+' · delivery unconfirmed'
 }catch{delivered.delete(k);$('activity').textContent='Notification failed. Check official sources.'}
}
function parse(d){
 const time=Date.now(),updated=Date.parse(d.updated)
 if(!Array.isArray(d.features)||d.pagination?.next||!Number.isFinite(updated)||updated>time+90000||time-updated>1800000)throw Error()
 const rows=new Map(),gone=new Set()
 for(const f of d.features){
 const p=f.properties
 if(p.status!=='Actual'||(p.scope&&p.scope!=='Public')||/test|exercise/i.test(p.event))continue
 if(['Cancel','Update'].includes(p.messageType))for(const r of p.references||[])gone.add(r.identifier)
 if(!['Alert','Update'].includes(p.messageType))continue
 const end=Math.min(Date.parse(p.expires),Date.parse(p.ends||p.expires)),start=Date.parse(p.effective),sent=Date.parse(p.sent)
 if(!p.id||!p.event||![end,start,sent].every(Number.isFinite)||sent>time+90000)throw Error()
 if(start<=time&&time<end)rows.set(p.id,{...p,start,end,sent,url:f.id})
 }
 return [...rows.values()].filter(a=>!gone.has(a.id)).sort((a,b)=>(rank[a.severity]??4)-(rank[b.severity]??4)||a.end-b.end)
}
function distance(p,[lon,lat]){
 const r=Math.PI/180
 return 12742*Math.asin(Math.min(1,Math.sqrt(Math.sin((lat-p.lat)*r/2)**2+Math.cos(p.lat*r)*Math.cos(lat*r)*Math.sin((lon-p.lon)*r/2)**2)))
}
function nearby(v){
 const u=cache.usgs
 if(!navigator.onLine||!u||now()-u.at>limitFor('usgs'))return 'USGS observations unavailable'
 if(!u.data.every(f=>f.geometry?.coordinates?.length>=2&&f.geometry.coordinates.slice(0,2).every(Number.isFinite)))return 'USGS location data unavailable'
 const q=u.data.map(f=>[distance(v.point,f.geometry.coordinates),f.properties]).filter(([km,r])=>km<=300&&now()*1000-r.time<86400000&&r.mag>=2.5).sort((a,b)=>b[1].time-a[1].time)
 return 'USGS M2.5+ · 300 km · past day · '+q.length+' reported'+(q.length?' · latest M'+q[0][1].mag+' at '+Math.round(q[0][0])+' km · '+clock(q[0][1].time):'')
}
function draw(v){
 v.quakes.textContent=nearby(v)
 const ok=fresh(v),active=ok?v.rows.filter(a=>a.end>Date.now()):[]
 const state=ok?v.at+'|'+active.length:v.error||'Checking NWS…'
 if(v.state===state)return
 v.state=state
 const open=new Set([...v.body.querySelectorAll('details[open]')].map(d=>d.dataset.id))
 v.body.replaceChildren()
 if(!ok){add(v.body,'strong',v.error||(!navigator.onLine?'Offline · check official sources':'NWS check pending or delayed'));return}
 add(v.body,'small','NWS checked '+clock(v.at)+' · request '+v.ms+' ms · '+active.length+' active')
 if(!active.length)add(v.body,'p','No active notices returned for this point. Conditions may change.')
 if(new Set(active.map(a=>a.event)).size>1)add(v.body,'strong','Multiple notice types overlap here. Review each instruction.')
 for(const a of active){
 const urgent=rank[a.severity]<2,el=add(v.body,'details','')
 el.dataset.id=a.id;el.open=open.has(a.id)||urgent&&!v.seen.has(a.id);v.seen.add(a.id)
 if(urgent)el.className='urgent'
 add(el,'summary',a.event+' · '+a.severity)
 add(el,'small',a.senderName+' · issued '+new Date(a.sent).toLocaleString()+' · expires '+new Date(a.end).toLocaleString())
 add(el,'p',a.headline||a.areaDesc)
 add(el,'small','First displayed '+clock(v.arrivals.get(a.id)||v.at)+' · '+Math.max(0,Math.round(((v.arrivals.get(a.id)||v.at)-a.sent)/1000))+'s after issue on this page')
 if(!v.arrivals.has(a.id))v.arrivals.set(a.id,v.at)
 add(el,'p',a.instruction||a.description||'Consult the official notice.')
 if(/^https:\/\/api\.weather\.gov\/alerts\//.test(a.url))add(el,'a','NWS record ↗').href=a.url
 const ack=add(el,'button',v.acks.has(a.id)?'Acknowledged on this device':'Acknowledge')
 ack.disabled=v.acks.has(a.id)
 ack.onclick=()=>{v.acks.add(a.id);ack.textContent='Acknowledged on this device';ack.disabled=true}
 if(urgent)tell(v,a)
 }
}
async function check(v){
 if(v.busy||!navigator.onLine||!places.has(v.key))return
 v.busy=true
 try{
 const start=performance.now(),r=await fetch('https://api.weather.gov/alerts/active?point='+v.key,{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(13000)})
 if(!r.ok)throw Error()
 const rows=parse(await r.json())
 if(places.get(v.key)!==v)return
 v.rows=rows;v.at=Date.now();v.ms=Math.round(performance.now()-start);v.error=''
 }catch{v.at=0;v.error='NWS point check unavailable or stale. Check weather.gov.'}
 finally{v.busy=false;if(places.get(v.key)===v)draw(v)}
}
function create(p){
 if(!p.name||typeof p.name!=='string'||![p.lat,p.lon].every(Number.isFinite)||Math.abs(p.lat)>90||Math.abs(p.lon)>180)return false
 const key=p.lat.toFixed(4)+','+p.lon.toFixed(4)
 if(places.size>=5||places.has(key))return false
 const el=add($('locations'),'div','');el.className='place'
 add(el,'b',p.name);add(el,'small',key)
 const v={point:p,key,body:add(el,'div',''),quakes:add(el,'small',''),acks:new Set(),arrivals:new Map(),seen:new Set(),at:0}
 places.set(key,v)
 const link=add(el,'a','Local forecast ↗ ')
 link.href='https://forecast.weather.gov/MapClick.php?lat='+p.lat+'&lon='+p.lon
 add(el,'button','Remove').onclick=()=>{
 places.delete(key);el.remove();hint();$('shelters').replaceChildren()
 if(!persist())$('placeStatus').textContent='Could not erase saved location. Clear site storage.'
 }
 draw(v);check(v);return true
}
try{for(const p of JSON.parse(read('places')||'[]'))create(p)}catch{$('placeStatus').textContent='Saved places unreadable.'}
hint()
form.onsubmit=e=>{
 e.preventDefault()
 const ok=create({name:$('placeName').value.trim(),lat:Number($('north').value),lon:Number($('east').value)})
 $('placeStatus').textContent=!ok?'Use a named, unique point. Maximum five.':persist()?'Saved.':'Session only. Storage unavailable.'
 if(ok){form.reset();$('accuracy').textContent=''}
}
let shelterTime=0
$('findShelters').onclick=async()=>{
 const box=$('shelters')
 box.textContent='Checking FEMA…'
 $('findShelters').disabled=true
 try{
 const r=await fetch('https://gis.fema.gov/arcgis/rest/services/NSS/OpenShelters/FeatureServer/0/query?where=1%3D1&outFields=shelter_name,address,city,state,shelter_status,latitude,longitude&returnGeometry=false&f=json',{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(15000)})
 if(!r.ok)throw Error()
 const d=await r.json()
 if(!Array.isArray(d.features)||d.exceededTransferLimit||!navigator.onLine)throw Error()
 const rows=d.features.map(f=>f.attributes).filter(a=>String(a.shelter_status).toLowerCase()==='open'&&a.shelter_name)
 shelterTime=Date.now()
 box.textContent='FEMA checked '+clock(shelterTime)+' · '+rows.length+' open listings returned. Verify locally.'
 if(rows.length){
 for(const point of places.size?[...places.values()].map(v=>v.point):[null]){
 if(point)add(box,'b',' · '+point.name)
 const sorted=rows.map(a=>[point&&[a.longitude,a.latitude].every(Number.isFinite)?distance(point,[a.longitude,a.latitude]):Infinity,a]).sort((a,b)=>a[0]-b[0])
 for(const [km,a] of sorted.slice(0,5))add(box,'p',[a.shelter_name,a.address,a.city,a.state,Number.isFinite(km)?Math.round(km)+' km':''].filter(Boolean).join(' · '))
 }
 }
 }catch{box.textContent='FEMA listings unavailable. Check local sources.'}
 finally{$('findShelters').disabled=false}
}
function refresh(){for(const v of places.values())check(v)}
setInterval(refresh,60000)
addEventListener('online',refresh)
function update(){
 if(!navigator.onLine)$('pulse').textContent='Offline · monitoring unavailable'
 if(shelterTime&&(!navigator.onLine||Date.now()-shelterTime>600000)){shelterTime=0;$('shelters').textContent='Check FEMA again for current listings.'}
 for(const v of places.values()){if(!navigator.onLine){v.at=0;v.error='Offline · alerts unavailable'}draw(v)}
 for(const [k,t] of delivered)if(t<=Date.now())delivered.delete(k)
 $('timings').textContent=feeds.map(k=>{
 const r=cache[k]
 return k.toUpperCase()+' · '+(!navigator.onLine||!r||now()-r.at>limitFor(k)?'unavailable':Math.max(0,Math.round(now()-r.at))+'s since check · fetch '+r.latencyMs+' ms')
 }).join('\n')
}
$('timings').style.whiteSpace='pre-line'
addEventListener('offline',update);setInterval(update,2000);update()
})()

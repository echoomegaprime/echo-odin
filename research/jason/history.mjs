// Run from research/jason. Pinned data replay only. No warning or score writes.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {derivedClass} from './history_flux.mjs'
import * as m from './model.js'
const raw=readFileSync('history-input.json.gz'), d=JSON.parse(gunzipSync(raw))
const rows=[], add=(test,result,limits)=>rows.push({test,result,limits})
const finite=Number.isFinite, min=(t,s)=>(Date.parse(t)-Date.parse(s))/60000
function median(a){
  assert(a.length && a.every(finite))
  const v=[...a].sort((a,b)=>a-b),mid=Math.floor(v.length/2)
  return (v[mid]+v[(v.length-1)>>1])/2
}
const close=(x,y)=>assert(Math.abs(x-y)<1e-8)
const e=d.auto, eta=min(e.arrival_utc,e.spike_time_utc)
const wind=d.wind.slice(1),lead=v=>1500000/v/60
const anchor=wind.find(r=>r[0]===e.spike_time_utc)
assert(anchor && Date.parse(e.logged_at_utc)<Date.parse(e.window_start_utc))
add('L1 arrival · Dec 17, 2026', 'At '+e.speed_km_s+' km/s, 1.5 million km gives '+lead(e.speed_km_s).toFixed(2)+' min vs '+eta.toFixed(2)+' min logged. NOAA propagated '+min(anchor[11],anchor[0]).toFixed(2)+' min at '+anchor[1]+' km/s.', 'Different inputs. Both are estimates. No independent ground arrival timestamp.')
const err=[],lags=[]
for(const [t,v,n,,,,,,,,,arrival] of wind){
  if(v>0 && min(arrival,t)>0) err.push(Math.abs(lead(v)-min(arrival,t)))
  if(n>0){
    const lag=m.lagMinutes(n)
    close(lag*n,1450)
    lags.push(lag)
  }
}
const span=wind[0][0].slice(0,10)+' to '+wind.at(-1)[0].slice(0,10)
add('Transit · NOAA SWPC',err.length+' valid minutes, median absolute difference '+median(err).toFixed(1)+' min vs NOAA propagation.',span+'. Constant distance comparison between models, not measured skill.')
add('Density lag · 1450/Np',lags.length+' positive samples verified, median '+median(lags).toFixed(1)+' min.',span+'. Record only. Separate from transit, no physical response inferred.')
const fl=d.flares.filter(r=>r.end_time&&r.max_class&&r.max_xrlong>0)
const match=fl.filter(r=>r.max_class===m.fluxClass(r.max_xrlong)).length
assert.equal(m.fluxClass(d.shock.flare_peak_flux),d.shock.flare_peak_class)
const truncated=fl.filter(r=>r.max_class===derivedClass(r.max_xrlong)).length
add('GOES peak class',match+'/'+fl.length+' matched NOAA rounding to nearest vs '+truncated+'/'+fl.length+' truncating. Dec 12 '+d.shock.flare_peak_class+' reproduced.', 'Dec 13–20, 2026 completed flares. Truncation selected after inspection. Use NOAA labels first.')
const ids=new Set(),counts={Direct:0,Grid:0,Ghost:0}
for(const [id,t,lon,lat,mag] of d.quakes){
  assert(!ids.has(id)&&mag>=5&&t>=946684800&&t<1767225600)
  ids.add(id)
  const dist=Math.abs((lon+120.5+540)%360-180)
  const v=m.verdictForLongitude(lon).verdict
  assert.equal(v,dist<=1.2?'Direct':dist<=10?'Grid':'Ghost')
  counts[v]++
}
add('USGS M5+ · 2000–2025',ids.size+' events. '+counts.Direct+' Direct, '+counts.Grid+' Grid, '+counts.Ghost+' Ghost.', 'Fixed longitude bands around −120.5°. Descriptive counts only, no forecast or exposure correction.')
const rad=Math.PI/180
function km(f,p){
  const [x,y]=f.geometry.coordinates
  return 12742*Math.asin(Math.min(1,Math.hypot(Math.sin((p.lat-y)*rad/2),Math.sqrt(Math.cos(p.lat*rad)*Math.cos(y*rad))*Math.sin((p.lon-x)*rad/2))))
}
const events=d.events.features.filter(f=>f.properties.time>=Date.parse(e.window_start_utc)&&f.properties.time<Date.parse(e.window_end_utc)&&f.properties.mag>=e.magnitude_floor)
assert(d.events.metadata.generated>Date.parse(e.window_end_utc)&&d.events.metadata.count===d.events.features.length)
add('Dec 17–18 IMF flag · USGS M5+',events.length+' worldwide in the 24 h window. Nearest distances to '+e.flagged.map(p=>p.zone+' '+Math.round(Math.min(...events.map(f=>km(f,p))))+' km').join(', ')+'.','No predefined radius supplied. No hit or miss assigned. Independent of the frozen score.')
const currents=[],factors=[],quality={}
let changed=0
for(const key of ['field10','field70','field130']){
  const stamp=d.urls[key].split('/').pop().slice(0,15)
  const ix=wind.find(r=>r[0].replace(/[-:]/g,'').startsWith(stamp.slice(0,13)))
  assert(ix&&ix[2]>0)
  const lag=m.lagMinutes(ix[2])
  for(const f of d[key].features){
    const {Ex,Ey,quality_flag:q}=f.properties
    if(!finite(Ex)||!finite(Ey))continue
    quality[q]=(quality[q]||0)+1
    const field=Math.hypot(Ex,Ey), sigma=1/50
    const j=field*1e-6*sigma
    const a=m.groundAbsorption(field,sigma)
    close(j*1e6,a)
    currents.push(j*1e9)
    factors.push(a)
    close(m.adjustLag(lag,a)*(1+a),lag)
    const v=m.verdictForLongitude(f.geometry.coordinates[0]).verdict
    const i=['Direct','Grid','Ghost'].indexOf(v)
    const adjusted=m.adjustVerdict(v,a)
    assert.equal(adjusted,['Direct','Grid','Ghost'][Math.min(2,Math.max(0,i+(a>=1?-1:a<.25?1:0)))])
    if(adjusted!==v)changed++
  }
}
add('J = σE · NOAA/USGS EMTF',currents.length+' modeled cells across 3 Dec 20 frames. Median |J| '+median(currents).toFixed(2)+' nA/m².', 'Assumed uniform 50 Ω·m, not direct ground current. All quality flags included '+JSON.stringify(quality)+'.')
add('Ground adjustments',factors.length+' lag and verdict checks. Median absorption '+median(factors).toFixed(3)+', '+changed+' verdict changes.', 'Same-minute density and modeled field used only to check arithmetic. No causal timing or weather validation.')
assert.equal(m.groundAbsorption(null,null),null)
assert.equal(m.adjustLag(null,null),null)
assert.equal(m.lagMinutes(null),null)
const report={rows,inputsSha256:createHash('sha256').update(raw).digest('hex'),captured:d.utc,sources:d.urls}
writeFileSync('history.json',JSON.stringify(report,null,2)+'\n')
console.log(rows.map(r=>r.result))

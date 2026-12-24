// One coordinate convention for drawing, hit testing and checking USGS outcomes.
import {Vector3, Ray, Sphere} from 'three'
export const targets=[['Vanuatu',-13.9,167.1],['Japan Izu/Bonin',30.5,140.8],['NZ Hikurangi',-37.6,178.3],['Midland',32,-102.1],['California target',40.2,-121.4]]
const rad=Math.PI/180
export function unit([lon,lat]){
 const a=lat*rad,b=lon*rad
 return new Vector3(Math.cos(a)*Math.sin(b),Math.sin(a),Math.cos(a)*Math.cos(b))
}
export function surface(camera,x,y){
 const dir=new Vector3(x,y,0.5).unproject(camera).sub(camera.position).normalize()
 return new Ray(camera.position,dir).intersectSphere(new Sphere(new Vector3(),1),new Vector3())
}
export function arc(a,b){
 const p=unit(a),q=unit(b),n=Math.ceil(p.angleTo(q)*60)
 if(p.dot(q)<-0.99999999)throw Error('ambiguous arc')
 const points=[]
 for(let j=1;j<=n;j++)for(const k of [j-1,j])points.push(p.clone().lerp(q,k/n).setLength(1.006))
 return points
}
// Every published zone component is a small spherical polygon. Count each
// earthquake once in the union of a zone's rings, including boundary points.
function ringTest(r){
 const v=r.map(unit)
 const c=v.reduce((a,x)=>a.add(x),new Vector3()).normalize()
 if(!v.every(x=>c.dot(x)>0))throw Error('ambiguous polygon')
 return p=>{
  if(c.dot(p)<=0)return false
  let sum=0
  for(let i=0;i<v.length;i++){
   const a=v[i],b=v[(i+1)%v.length]
   if(a.distanceToSquared(p)<1e-18)return true
   const cross=p.dot(a.clone().cross(b)),dot=a.dot(b)-a.dot(p)*b.dot(p)
   if(Math.abs(cross)<1e-12 && dot<0)return true
   sum+=Math.atan2(cross,dot)
  }
  return Math.abs(sum)>Math.PI
 }
}
export function regions(grid){
 const items=targets.map(([name,lat,lon],i)=>{
  const center=unit([lon,lat])
  return {id:'echo-'+i,name,i,lat,lon,shape:[name,lat,lon,300],contains:p=>center.angleTo(p)*6371<=300+1e-8}
 })
 for(const z of grid?.zones||[]){
  const tests=z.polygons.map(ringTest)
  items.push({id:'grid-'+z.name,name:z.name,shape:[z.name,z.polygons],contains:p=>tests.some(test=>test(p))})
 }
 if(new Set(items.map(z=>z.id)).size!==items.length)throw Error('duplicate zone')
 return items
}
const epoch=t=>Number.isSafeInteger(t)&&t>0&&t<=Date.now()/1000+30
const prob=x=>Number.isFinite(x)&&x>=0&&x<=1
export function record(d,t,kind){
 if(d?.protocol!=='ODIN-hour-v1'||d.kind!==kind||d.start!==t||!Number.isSafeInteger(t)||t%3600)throw Error('wrong record')
 if(kind==='issue'){
  if(!epoch(d.issued)||t-d.issued<300||t-d.issued>1800||JSON.stringify(d.zones)!==JSON.stringify(targets)||
    !Array.isArray(d.rows)||d.rows.length!==targets.length||d.rows.some((r,i)=>r.zone!==targets[i][0]||
    !prob(r.sat)||r.flag!==(r.sat>=.8)||!['rate','odin','cluster'].every(k=>prob(r.prob?.[k]))))throw Error('invalid issue')
 }else{
  if(kind!=='outcome'||!epoch(d.checked)||d.checked<t+90000||!Array.isArray(d.events))throw Error('early outcome')
  const seen=new Set()
  for(const e of d.events){
   if(!Array.isArray(e)||e.length!==5)throw Error('invalid event')
   const [id,at,x,y,m]=e
   if(typeof id!=='string'||!/^[A-Za-z0-9_-]{1,64}$/.test(id)||seen.has(id)||
     ![at,x,y,m].every(Number.isFinite)||at<t||at>=t+3600||Math.abs(x)>180||Math.abs(y)>90||m<5)throw Error('invalid event')
   seen.add(id)
  }
 }
 return d
}
export function eventsIn(zone,outcome){
 return outcome.events.filter(e=>zone.contains(unit([e[2],e[3]])))
}
export function grade(flag,events){
 if(!events)return 'Awaiting outcome'
 return flag?(events.length?'Hit':'False alarm'):(events.length?'Miss':'Quiet')
}
// Optional public site attestation of Jason's independent submissions.
// Never derive a probability from an outline, satellite measurement or color.
export function partner(d,t,z,model){
 if(!d||d.protocol!=='ODIN-zone-v1'||d.start!==t||d.seconds!==3600||d.minMagnitude!==5||
    !Array.isArray(d.rows)||d.rows.length>2000)throw Error('target mismatch')
 const matches=d.rows.filter(r=>r?.model===model&&JSON.stringify(r.shape)===JSON.stringify(z.shape))
 if(!matches.length)return null
 const r=matches[0]
 if(matches.length!==1||!epoch(r.issued)||!epoch(r.received)||r.issued>r.received||r.issued<t-1800||r.received>t-300||
    !prob(r.probability)||typeof r.flag!=='boolean'||typeof r.revision!=='string'||!r.revision.trim()||r.revision.length>96)throw Error('invalid submission')
 return r
}

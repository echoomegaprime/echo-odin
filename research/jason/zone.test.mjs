import test from 'node:test'
import assert from 'node:assert/strict'
import {arc,unit,regions,eventsIn,record,partner,grade,targets} from './zone-evidence.js'
import {verifyOdin} from './watch.js'
const t=1710000000, ring=[[179,-2],[-179,-2],[-179,2],[179,2],[179,-2]]
const a=regions({zones:[{name:'A',polygons:[ring,ring]}]}).at(-1)
const event=['evt',t,179.5,0,5]
const outcome={protocol:'ODIN-hour-v1',kind:'outcome',start:t,checked:t+90000,events:[event]}
test('short arc across the dateline and equivalent longitudes',()=>{
 const pts=arc([179,0],[-179,0])
 assert.ok(pts.every(p=>p.z<-.99))
 assert.ok(unit([-179.9,1]).distanceTo(unit([180.1,1]))<1e-12)
 assert.throws(()=>arc([0,0],[180,0]))
 assert.throws(()=>verifyOdin({model:'jason-odin-thor',schema:'odin-view-v1',status:'published',revision:'demo',issued_utc:'2020-01-01T00:00:00Z',valid_until_utc:'2021-01-01T00:00:00Z',paths:[[[0,0],[180,0]]]},0))
})
test('spanning two degrees, with boundary included and no antipodal match',()=>{
 for(const p of [[179,0],[180,0],[-179.7,1],[-179,2]])assert.ok(a.contains(unit(p)))
 for(const p of [[178,0],[0,0],[-1,1],[179,10]])assert.ok(!a.contains(unit(p)))
 assert.equal(eventsIn(a,outcome).length,1)
})
test('distinct circle geometry, overlapping rings, missing vs quiet',()=>{
 const v=regions()[0]
 assert.ok(v.contains(unit([167.1,-13.9+299/6371*180/Math.PI])))
 assert.ok(!v.contains(unit([167.1,-13.9+301/6371*180/Math.PI])))
 assert.deepEqual([grade(true,null),grade(false,[]),grade(true,[]),grade(false,[event]),grade(true,[event])],
  ['Awaiting outcome','Quiet','False alarm','Miss','Hit'])
})
test('reject revised duplicates, early checks, cross-hour or malformed records',()=>{
 assert.ok(record(outcome,t,'outcome'))
 for(const bad of [{events:[event,[...event.slice(0,4),5.3]]},{checked:t+89999},{events:[['x',t+3600,1,1,5]]},{events:[['x',t,1,1,4.9]]},{kind:'issue'},{protocol:'other'},{start:t+3600}])
   assert.throws(()=>record({...outcome,...bad},t,'outcome'))
})
test('exact centers and clock required for Echo',()=>{
 const issue={protocol:'ODIN-hour-v1',start:t,issued:t-300,kind:'issue',zones:targets,rows:targets.map(([zone])=>({zone,flag:true,sat:.8,prob:{rate:0,cluster:.2,odin:.3}}))}
 assert.ok(record(issue,t,'issue'))
 for(const patch of [{issued:t-299},{zones:targets.slice().reverse()},{rows:issue.rows.slice(1)}])
  assert.throws(()=>record({...issue,...patch},t,'issue'))
})
test('different model, geometry or late receipt cannot earn a result',()=>{
 const model='jason-model-2',r={shape:a.shape,issued:t-600,received:t-400,model,flag:false,probability:0,revision:'example'}
 const d={protocol:'ODIN-zone-v1',start:t,seconds:3600,minMagnitude:5,rows:[r]}
 assert.equal(partner(d,t,a,model).probability,0)
 assert.equal(partner(d,t,a,'jason-odin-thor'),null)
 assert.equal(partner(d,t,regions()[0],model),null)
 for(const bad of [{received:t-30},{issued:t-350},{probability:null},{revision:''},{flag:undefined}])
  assert.throws(()=>partner({...d,rows:[{...r,...bad}]},t,a,model))
 assert.throws(()=>partner({...d,rows:[r,r]},t,a,model))
})

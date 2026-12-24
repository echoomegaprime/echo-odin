import test from 'node:test'
import assert from 'node:assert/strict'
import {verifyGrid,verifyOdin,verifyEcho} from './watch.js'
import {normalizeOdinSnapshot} from './model.js'

const now=Date.now()
const packet={
  model:'jason-odin-thor',schema:'odin-view-v1',status:'published',revision:'fixture',
  issued_utc:new Date(now-10000).toISOString(),valid_until_utc:new Date(now+90000).toISOString(),
  paths:[[[1,2],[3,4]]]
}
const pts=n=>Array.from({length:n},(_,j)=>({name:'sample'+j,lon:j,lat:j}))
const grid={known_points:pts(12),cross_points:pts(20),v2_nodes:pts(4),axis_meridian:-120.5,live:{},zones:[{name:'test',polygons:[[[0,0],[1,1],[1,0]]]}]}
test('the disconnected source supplies no model data',()=>{
  assert.equal(verifyOdin({...packet,status:'disconnected'},0),null)
})
test('a projection has its own identity, version, bounds and clock',()=>{
  assert.deepEqual(verifyOdin(packet,0).paths,packet.paths)
  for(const bad of [{schema:'other'},{model:'echo'},{revision:' '},{paths:[]},{paths:[[[0,0],[181,90]]]},
    {valid_until_utc:packet.issued_utc},{issued_utc:new Date(now+60000).toISOString()}]){
    assert.throws(()=>verifyOdin({...packet,...bad},0))
  }
  assert.throws(()=>verifyOdin(packet,now))
})
test('a grid cannot become an Odin-Thor projection',()=>{
  assert.throws(()=>verifyOdin(grid,0))
  assert.throws(()=>verifyGrid(packet,normalizeOdinSnapshot))
})
test('the public grid requires valid polygons in longitude, latitude order',()=>{
  assert.equal(verifyGrid(grid,normalizeOdinSnapshot).grid.zones.length,1)
  for(const p of [[180,91],[0,Infinity],[null,5],['5',0],[0,0,0]]){
    assert.throws(()=>verifyGrid({...grid,zones:[{name:'test',polygons:[[p,[0,1],[1,0]]]}]},normalizeOdinSnapshot))
  }
})
test('an unsigned or changed Echo summary cannot create a score',async()=>{
  await assert.rejects(()=>verifyEcho({message:'{}'},0))
  await assert.rejects(()=>verifyEcho({message:'{}',signature:'ff'.repeat(64)},0))
})

import {test} from 'node:test'
import assert from 'node:assert/strict'
import {generateKeyPairSync,sign,verify} from 'node:crypto'
import {participantFiles,digest,models} from './partner-feed.js'
import {targets,partner,regions} from './zone-evidence.js'
const pair=()=>generateKeyPairSync('ed25519')
const site=pair(),actors=models.map(pair)
const pub=k=>k.publicKey.export({type:'spki',format:'der'}).subarray(-32).toString('hex')
function envelope(k,d){
 const message=JSON.stringify(d)
 return {message,signature:sign(null,Buffer.from(message),k.privateKey).toString('hex')}
}
function read(e){
 if(!verify(null,Buffer.from(e.message),site.publicKey,Buffer.from(e.signature,'hex')))throw Error('untrusted')
 return JSON.parse(e.message)
}
const t=1710000000,input='1'.repeat(64)
const issue={start:t,issued:t-1100,digest:await digest('example issue')}
function file(i,changes={},override={},who=actors[i]){
 const model=models[i],revision=String(i+2).repeat(64)
 const f={model,revision,protocol:'ODIN-participant-v1',start:t,seconds:3600,minMagnitude:5,
  input,issued:t-850,rows:targets.map(z=>({shape:[...z,300],probability:i/10,flag:!!i})),...changes}
 return envelope(site,{model,revision,protocol:'ODIN-receipt-v1',start:t,input,received:t-600,
  echo:issue.digest,author:pub(who),submission:envelope(who,f),...override})
}
function feed(a,b,echo=issue){
 return participantFiles(async(url,optional)=>{
  assert.equal(optional,true)
  assert.match(url,/^\/globe\/data\/forecast-1710000000-jason-(odin-thor|model-2)\.json$/)
  return url.endsWith('model-2.json')?b:a
 },read,pub(site),t,echo)
}
test('both independent participant files survive exact-area selection, including zero',async()=>{
 const out=await feed(file(0),file(1))
 for(const z of regions())assert.deepEqual(out.map((d,i)=>partner(d,t,z,models[i]).probability),[0,.1])
})
test('missing and tampered files cannot create scores or erase a valid peer',async()=>{
 const broken=file(0);broken.message+=' '
 for(const a of [null,broken,file(0,{}, {author:pub(actors[1])}),file(0,{}, {},site)]){
  const [x,y]=await feed(a,file(1))
  assert.equal(x,a===null?null:false);assert.equal(y.rows.length,5)
 }
})
test('replay and malformed, late, shifted or unbound packets fail',async()=>{
 for(const patch of [{issued:t-500},{issued:t-1801},{start:t+3600},{model:models[1]},{seconds:86400},{minMagnitude:4.5},
  {input:'b'.repeat(64)},{rows:[]},{rows:targets.map(z=>({shape:[...z,301],probability:.4,flag:true}))}]){
  assert.deepEqual(await feed(file(0,patch),null),[false,null])
 }
 for(const patch of [{echo:'a'.repeat(64)},{received:t-299},{revision:1},{author:'wrong'}])
  assert.deepEqual(await feed(file(0,{},patch),null),[false,null])
 assert.deepEqual(await feed(file(0),file(1),null),[false,false])
})
test('shared key or mismatched inputs suppress both cards',async()=>{
 assert.deepEqual(await feed(file(0),file(1,{},{},actors[0])),[false,false])
 const other={input:'4'.repeat(64)}
 assert.deepEqual(await feed(file(0),file(1,other,other)),[false,false])
})

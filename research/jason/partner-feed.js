// Hour-specific receipts are independent of the index that the judge replaces.
// The site attests to the approved issuer and the on-time receipt. It never
// forwards private model inputs or signs on behalf of either participant.
import {targets} from './zone-evidence.js'
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)
const raw=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16))
const bytes=s=>new TextEncoder().encode(s)
export const models=['jason-odin-thor','jason-model-2']
export async function digest(s){
 const a=await crypto.subtle.digest('SHA-256',bytes(s))
 return Array.from(new Uint8Array(a),x=>x.toString(16).padStart(2,'0')).join('')
}
export async function authorDocument(receipt,model,t,issue,siteKey){
 const r=receipt,doc=r?.submission
 if(!models.includes(model)||r?.protocol!=='ODIN-receipt-v1'||r.model!==model||
    !Number.isSafeInteger(t)||t%3600||r.start!==t||!Number.isSafeInteger(r.received)||
    r.received<t-1800||r.received>t-300||r.received>Date.now()/1000+30||
    !hex(r.author,64)||r.author===siteKey||!hex(r.revision,64)||!hex(r.input,64)||
    !issue||issue.start!==t||issue.issued>r.received||r.echo!==issue.digest||
    !hex(r.echo,64)||typeof doc?.message!=='string'||doc.message.length>16000||
    !hex(doc.signature,128))throw Error('invalid site receipt')
 const key=await crypto.subtle.importKey('raw',raw(r.author),'Ed25519',false,['verify'])
 if(!await crypto.subtle.verify('Ed25519',key,raw(doc.signature),bytes(doc.message)))throw Error('author signature')
 const p=JSON.parse(doc.message)
 if(p.protocol!=='ODIN-participant-v1'||p.model!==model||p.revision!==r.revision||
    p.start!==t||p.seconds!==3600||p.minMagnitude!==5||p.input!==r.input||
    !Number.isSafeInteger(p.issued)||p.issued<t-1800||p.issued>r.received||
    !Array.isArray(p.rows)||p.rows.length!==targets.length)throw Error('target mismatch')
 const rows=p.rows.map((v,i)=>{
  const expected=[...targets[i],300]
  if(JSON.stringify(v.shape)!==JSON.stringify(expected)||typeof v.flag!=='boolean'||
     !Number.isFinite(v.probability)||v.probability<0||v.probability>1)throw Error('invalid zone')
  return {model,shape:expected,issued:p.issued,received:r.received,revision:p.revision,probability:v.probability,flag:v.flag}
 })
 return {protocol:'ODIN-zone-v1',start:t,seconds:3600,minMagnitude:5,rows,input:r.input,author:r.author}
}
export async function participantFiles(json,verify,siteKey,t,issue){
 const results=await Promise.allSettled(models.map(async model=>{
  const file=await json('/globe/data/forecast-'+t+'-'+model+'.json',true)
  if(file===null)return null
  return authorDocument(await verify(file),model,t,issue,siteKey)
 }))
 const [a,b]=results.map(x=>x.value)
 if(a&&b&&(a.input!==b.input||a.author===b.author))return [false,false]
 return results.map(x=>x.status==='rejected'?false:x.value)
}

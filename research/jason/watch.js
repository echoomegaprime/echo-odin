import {unit} from './zone-evidence.js'
import {zoneView} from './zone-view.js'
// The public grid, the Echo trial and any future Jason feed have distinct clocks.
// A new choice must never inherit another model's features or scores.
const ECHO_KEY = 'fd4b4054cb7f67e97819c0f4f1d40d440179c75a4ed0d7b18201d86d282d58d1'
const ids = ['echo','odin-thor','model-2']
const titles = ['Echo ODINTHOR','Jason’s Odin-Thor','Jason’s Model 2']
const hex = s => Uint8Array.from(s.match(/../g), b => parseInt(b,16))
const validCount = n => Number.isSafeInteger(n) && n >= 0
const iso = t => new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC'
const epoch = s => typeof s==='string' && /^\d{4}-\d\d-\d\dT/.test(s)
  ? Date.parse(/Z$|[+-]\d\d:\d\d$/.test(s)?s:s+'Z') : NaN
const fresh = (t,age) => Number.isFinite(t) && t <= Date.now()+30000 && t >= Date.now()-age
const E = (p,tag,text) => {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  p.append(el)
  return el
}

async function verifySignature(env) {
  if(typeof env?.message!=='string'||!/^([0-9a-f]{128})$/i.test(env.signature)) throw Error('signature')
  const key = await crypto.subtle.importKey('raw',hex(ECHO_KEY),'Ed25519',false,['verify'])
  if(!await crypto.subtle.verify('Ed25519',key,hex(env.signature),new TextEncoder().encode(env.message))) throw Error('signature')
  return JSON.parse(env.message)
}

export async function verifyEcho(env,last) {
  const d=await verifySignature(env)
  if(d.protocol!=='ODIN-hour-v1'||!validCount(d.checked)||d.checked<last||
      !Array.isArray(d.byZone)||d.byZone.length!==5||d.byZone.some(z=>!validCount(z.n))||
      d.byZone.reduce((n,z)=>n+z.n,0)!==d.scored||
      d.checked*1000>Date.now()+30000||!Number.isFinite(new Date(d.checked*1000).valueOf())||
      ![d.issued,d.scored,d.pending,d.hits,d.misses,d.false,d.quiet,d.gaps,d.overdue].every(validCount)||
      d.scored+d.pending!==d.issued||d.hits+d.misses+d.false+d.quiet!==d.scored||
      (d.scored && ![d.brier?.odin,d.brier?.rate].every(x=>Number.isFinite(x)&&x>=0&&x<=1))) throw Error('trial data')
  return d
}

export function verifyGrid(d,normalize) {
  if(!Array.isArray(d?.zones)||!d.zones.length||d.zones.length>500||
     !Number.isFinite(d.axis_meridian)||Math.abs(d.axis_meridian)>180||!d.live||
     !d.zones.every(z=>Array.isArray(z.polygons)&&z.polygons.length&&
       z.polygons.every(r=>Array.isArray(r)&&r.length>=3&&r.every(point)))) throw Error('grid')
  const s=normalize(d)
  if(!s||s.zones.length!==d.zones.length)throw Error('zones')
  return {raw:d,grid:s}
}

const point = p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&Math.abs(p[0])<=180&&Math.abs(p[1])<=90

// Public, owner-supplied output only. Never guess a projection from the legacy
// axis, query a private repository or calculate a probability from a marker.
export function verifyOdin(d,last) {
  if(d?.model!=='jason-odin-thor'||d.schema!=='odin-view-v1') throw Error('identity')
  if(d.status==='disconnected') return null
  const t=epoch(d.issued_utc), end=epoch(d.valid_until_utc)
  if(d.status!=='published'||!Number.isFinite(t)||!Number.isFinite(end)||t> Date.now()+30000||
     t<last||end<=t||typeof d.revision!=='string'||!d.revision.trim()||d.revision.length>100||
     !Array.isArray(d.paths)||!d.paths.length||d.paths.length>100||
     !d.paths.every(r=>Array.isArray(r)&&r.length>=2&&r.length<=500&&r.every(point))) throw Error('projection')
  for(const path of d.paths)for(let i=1;i<path.length;i++){
    if(unit(path[i-1]).dot(unit(path[i])) < -0.99999999)throw Error('antipodal points')
  }
  return {t,end,revision:d.revision,paths:d.paths}
}

export function mountWatch({g,source,json,normalize,gridView}) {
  const root=document.documentElement
  const embed=new URLSearchParams(location.search).get('embed')==='1'&&self!==top
  const bar=E(document.body,'div')
  bar.id='model-watch'
  const picks=E(bar,'div')
  picks.setAttribute('role','group')
  picks.setAttribute('aria-label','Globe model')
  const buttons=ids.map((id,i)=>{
    const b=E(picks,'button')
    b.dataset.model=id
    b.setAttribute('aria-label',titles[i])
    E(b,'i')
    E(b,'span',['Echo ODINTHOR','Odin-Thor','Model 2'][i])
    b.onclick=()=>choose(id,true)
    return b
  })
  const clock=E(bar,'span')
  clock.setAttribute('role','status')
  const compare=E(bar,'button','Compare')
  compare.setAttribute('aria-haspopup','dialog')
  const dlg=E(document.body,'dialog')
  dlg.id='model-comparison'
  dlg.setAttribute('aria-labelledby','models-heading')
  const header=E(dlg,'header')
  E(header,'h2','Model comparison').id='models-heading'
  const close=E(header,'button','Close')
  close.onclick=()=>dlg.close()
  E(dlg,'p','Experimental research · USGS observations stay separate from model output.')
  const inspect=E(dlg,'button','Zone results · select an area and hour')
  inspect.setAttribute('aria-haspopup','dialog')
  const list=E(dlg,'div')
  list.className='models-list'
  const rows=ids.map((id,i)=>{
    const card=E(list,'section')
    E(card,'h3',titles[i])
    const state=E(card,'strong')
    const info=E(card,'div')
    const go=E(card,'button','Show on globe')
    go.setAttribute('aria-label','Show '+titles[i]+' on globe')
    go.onclick=()=>{dlg.close();choose(id,true);buttons[i].focus()}
    if(i!==1){
      const a=E(card,'a',i===0?'Trial records ↗':'God’s Eye ↗')
      a.href=i===0?'/globe/watch/#experiment':'https://themostunlikely.github.io/gods-eye-view/'
      a.target=i===0?'_top':'_blank';a.rel='noopener noreferrer'
    }
    return {card,state,info}
  })
  E(dlg,'p','A ranking requires all three forecasts for the same places, times and outcomes. Missing forecasts receive no score.')
  const footer=E(dlg,'footer')
  const refresh=E(footer,'button','Refresh sources')
  const checked=E(footer,'small')
  const forward=document.querySelector('#forward')
  const handle=document.querySelector('.og-handle')
  const handleLabel=handle?.textContent
  const canvas=document.querySelector('.og-canvas')
  const canvasLabel=canvas?.getAttribute('aria-label')
  let selected, snapshot, lastEcho=0, lastOdin=0, lastGrid=0
  const data={}, pending=new Set()
  const zones=zoneView({g,json,siteKey:ECHO_KEY,verify:verifySignature,E,dlg,button:inspect,update})
  let checkedAt=0
  function status(id,tone,headline,summary,lines){
    const i=ids.indexOf(id),row=rows[i]
    if(!g?.scene||document.querySelector('.og-fail'))summary='3D view unavailable · see Compare'
    const sig=JSON.stringify([tone,headline,summary,lines])
    if(row.sig!==sig){
      row.sig=sig
      row.state.textContent=headline
      row.state.dataset.tone=buttons[i].dataset.tone=tone
      buttons[i].title=titles[i]+' · '+headline
      row.info.replaceChildren()
      for(const text of lines)E(row.info,'p',text)
    }
    if(id===selected&&clock.textContent!==summary)clock.textContent=summary
  }
  function render(){
    const d=data.echo
    const gaps=d?.gaps===1?'1 hourly gap':(d?.gaps??0)+' hourly gaps'
    const ageOk=!!d&&fresh(d.checked*1000,300000)
    if(d){
      const latest=d.latest, t=latest?.start*1000
      const windowValid=Number.isFinite(t)&&t>0&&t<8.64e15
      const display=ageOk?'Signature verified':'Stale · signed summary'
      const gap=d.gaps||d.overdue
      const zero=Array.isArray(latest?.rows)&&latest.rows.some(r=>r?.zone==='Vanuatu'&&r.sat===0)
      const label=ageOk?(gap?'Coverage gap':'Signed trial'):'Stale trial'
      status('echo',ageOk&&!gap?'good':'warn',display,label+' · '+d.scored+' scored · '+d.pending+' pending',
        [iso(d.checked*1000)+' · '+d.issued+' zone-hours issued',
         d.scored+' scored · '+d.pending+' pending · '+gaps+' · '+d.overdue+' overdue',
         d.hits+' hits · '+d.misses+' misses · '+d.false+' false alarms · '+d.quiet+' quiet',
         d.scored?'Brier error · Echo '+d.brier.odin.toFixed(8)+' · rate '+d.brier.rate.toFixed(8)+' (lower is better)':'Awaiting scored outcomes',
         ...(windowValid?['Latest forecast starts '+iso(t)]:[]),
         ...(zero?['Vanuatu reports zero saturation. Check soil data coverage before interpreting this as dry ground.']:[])])
    }else unavailable('echo','No verified trial summary')
    if(forward)forward.textContent=ageOk?'Signed trial ↗ '+d.pending+' pending · '+d.scored+' scored'+(d.gaps?' · '+gaps:'')+(d.overdue?' · '+d.overdue+' overdue':''):'Current trial unavailable ↗'
    const j=data['odin-thor'], current=j&&j.end>Date.now()&&j.t<=Date.now()+30000
    if(j){
      status('odin-thor',current?'good':'warn',current?'Published projection':'Expired projection',
        current?'Jason’s projection · valid until '+iso(j.end):'Expired projection · observations only',
        ['Revision '+j.revision,'Issued '+iso(j.t),'Valid until '+iso(j.end),'No comparable score supplied.'])
    }else if(j===null){
      status('odin-thor','idle','Feed not connected','No Odin-Thor feed · observations only',
        ['No model geometry, forecasts or scores are available. USGS observations are independent.'])
    }else unavailable('odin-thor','No projection · observations only')
    const k=data['model-2']
    zones.sync(k)
    if(k){
      const l=k.raw.live
      const a=epoch(l.density_observed_utc),b=epoch(l.imf_observed_utc)
      const available=Number.isFinite(a)&&Number.isFinite(b)&&Number.isFinite(l.density)&&Number.isFinite(l.imf_bz_nt)&&
        l.wind_active===true&&l.imf_active===true&&l.wind_source_status==='ok'&&l.imf_source_status==='ok'
      const ok=available&&fresh(a,1200000)&&fresh(b,1200000)
      const label=ok?'Recent observations':available?'Stale observations':'Partial observations'
      status('model-2',ok?'good':'warn',label,k.grid.zones.length+' zones · '+label.toLowerCase(),
        [k.grid.zones.length+' mapped zones · public grid',
         'Solar wind · '+(Number.isFinite(a)?iso(a):'time unavailable'),
         'Magnetic field · '+(Number.isFinite(b)?iso(b):'time unavailable'),
         'The grid describes geometry. Archived flags have no comparable model score.'])
    }else unavailable('model-2','Grid unavailable · observations only')
    const layer=selected==='model-2'?k:selected==='odin-thor'&&current?j:null
    if(g?.scene&&gridView) gridView.sync(selected,layer||null)
    refresh.disabled=pending.size>0
    checked.textContent=pending.size?'Checking sources…':checkedAt?'Last check '+iso(checkedAt):''
  }
  function unavailable(id,msg){
    const loading=pending.has(id)&&data[id]===undefined
    status(id,'idle',loading?'Checking…':'Unavailable',loading?'Checking source…':msg,
      [loading?'Waiting for the source.':'No current output could be verified. Retry or check the source.'])
  }
  async function read(id){
    if(pending.has(id))return
    pending.add(id)
    try{
      if(id==='echo'){
        const d=await verifyEcho(await json('/globe/data/trial-signed.json'),lastEcho)
        lastEcho=d.checked;data.echo=d
      }else if(id==='model-2'){
        const k=verifyGrid(await json(source),normalize)
        const t=epoch(k.raw.live.updated_utc)
        if(!Number.isFinite(t)||t<lastGrid||t>Date.now()+30000)throw Error('grid time')
        lastGrid=t;data[id]=k
      }else{
        const j=verifyOdin(await json('/globe/data/jason-odin-thor.json'),lastOdin)
        if(j)lastOdin=j.t
        data[id]=j
      }
    }catch{data[id]=false}
    finally{pending.delete(id);checkedAt=Date.now();render()}
  }
  function update(all=false){
    read('echo');read('odin-thor')
    if(all||selected==='model-2'||dlg.open||data['model-2']!==undefined)read('model-2')
    render()
  }
  function currentURL(){
    const u=new URL(location.href)
    if(['#odin-grid','#solar-events'].includes(u.hash))return 'model-2'
    const id=u.searchParams.get('model')
    return ids.includes(id)?id:'echo'
  }
  function choose(id,push=false,expanded=false){
    if(!ids.includes(id))return
    const echo=id==='echo'
    if(g?.scene&&id!==selected){
      if(!snapshot||selected==='echo'){
        snapshot=Object.fromEntries(['odin','thor','junction','zones'].map(k=>[k,g.layers[k]]))
      }
      g.select(null)
      for(const k in snapshot)g.layers[k]=echo?snapshot[k]:false
      g.applyLayers()
    }
    selected=id
    root.dataset.view=id
    if(echo)window.dispatchEvent(new Event('resize'))
    if(canvas)canvas.setAttribute('aria-label',echo?canvasLabel:'Interactive Earth · '+titles[ids.indexOf(id)]+' · see model status for availability')
    if(handle)handle.textContent=echo?handleLabel:'USGS · LAYERS'
    buttons.forEach((b,i)=>{
      b.setAttribute('aria-pressed',String(ids[i]===id))
      rows[i].card.classList.toggle('active',ids[i]===id)
    })
    if(push){
      const u=new URL(location.href)
      if(['#odin-grid','#solar-events','#compare'].includes(u.hash))u.hash=''
      u.searchParams.set('model',id)
      if(u.href!==location.href)history.pushState(null,'',u)
    }
    if(embed)parent.postMessage({odinModel:id},location.origin)
    if(id==='model-2'&&!data[id])read(id)
    render()
    if(expanded&&id==='model-2')gridView?.expand()
  }
  compare.onclick=()=>{dlg.showModal();update(true)}
  refresh.onclick=()=>update(true)
  const restore=()=>choose(currentURL(),false,['#odin-grid','#solar-events'].includes(location.hash))
  addEventListener('popstate',restore)
  addEventListener('hashchange',restore)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)update()})
  document.querySelector('[data-a="open"]')?.addEventListener('click',e=>{
    e.stopPropagation();window.open('/globe/?model='+selected,'_top')
  })
  if(embed&&g)g.onRequestFullscreen=()=>{
    if(document.fullscreenElement)return document.exitFullscreen()
    const open=()=>window.open('/globe/?model='+selected,'_top')
    if(!document.documentElement.requestFullscreen)return open()
    document.documentElement.requestFullscreen().catch(open)
  }
  if(gridView)gridView.bind({choose,openGrid:zones.openGrid,reload:()=>read('model-2')})
  root.classList.add('has-models')
  // The weather dock also depends on the canvas offset, not just its size.
  window.dispatchEvent(new Event('resize'))
  restore()
  update()
  if(location.hash==='#compare')compare.click()
  setInterval(()=>{if(!document.hidden)update()},60000)
  setInterval(()=>{if(!document.hidden)render()},15000)
}

import {digest,models,participantFiles} from './partner-feed.js'
import {regions, surface, record, eventsIn, grade, partner} from './zone-evidence.js'
const pct=n=>(100*n).toFixed(4)+'%'
const utc=t=>new Date(t*1000).toISOString().slice(0,16).replace('T',' ')+' UTC'
const root='/globe/data/'
export function zoneView({g,json,siteKey,verify,E,dlg,button,update}){
 const panel=E(document.body,'dialog')
 panel.id='zone-results'
 panel.setAttribute('aria-labelledby','zone-title')
 const header=E(panel,'header')
 E(header,'h2','Zone results').id='zone-title'
 E(header,'button','Close').onclick=()=>panel.close()
 const controls=E(panel,'div')
 controls.className='zone-controls'
 function selector(label){
  const l=E(controls,'label',label),s=E(l,'select')
  s.setAttribute('aria-label',label)
  return s
 }
 const picker=selector('Area'),hour=selector('Forecast hour · UTC')
 const reload=E(controls,'button','Refresh')
 const note=E(panel,'p'),out=E(panel,'div')
 out.setAttribute('aria-live','polite')
 E(panel,'small','Research only · M5.0+ earthquakes in the selected UTC hour. Each event counts once within this area. Overlapping areas may share events.')
 let items=regions(),selected=items[0],index,request=0,session=0,grid,gridError=false,overlap=[]
 function option(s,v,label){const opt=E(s,'option',label);opt.value=v}
 function sync(k){
  if(k===grid)return
  if(k?.raw&&k.raw.live.updated_utc===grid?.raw?.live.updated_utc&&JSON.stringify(k.grid.zones)===JSON.stringify(grid.grid.zones))return
  grid=k
  try{items=regions(k?.grid);gridError=false}catch{items=regions();gridError=true}
  selected=items.find(z=>z.id===selected?.id)
  overlap=[]
  if(panel.open){
   fill()
   if(index)show();else renderHeader()
  }
 }
 function fill(){
  picker.replaceChildren()
  if(!selected)option(picker,'','Choose another area')
  const core=E(picker,'optgroup'),polys=E(picker,'optgroup')
  core.label='Echo · 300 km circles'
  polys.label='Model 2 · polygons'
  for(const z of items)option(z.i==null?polys:core,z.id,z.name)
  picker.value=selected?.id||''
 }
 function renderHeader(){
  const polygon=selected?.i==null
  const info=!selected?'Area unavailable. Select an available boundary.':polygon?
   'Model 2 polygon union · current outline applied to archived events. Echo’s 300 km forecasts have different boundaries.':
   'Echo · 300 km from '+selected.lat+'°, '+selected.lon+'°. A similarly named polygon covers a different area.'
  note.textContent=info+(overlap.length>1?' Overlapping zones here — '+overlap.map(z=>z.name).join(', ')+'.':'')+
   (gridError||grid===false?' Model 2 geometry unavailable.':'')
 }
 function card(parent,title){
  const c=E(parent,'article')
  E(c,'h3',title)
  return c
 }
 function forecast(c,p,flag,events,issued){
  E(c,'strong',pct(p))
  E(c,'p',(flag?'Flag':'No flag')+' · '+grade(flag,events))
  E(c,'small','Issued '+utc(issued))
 }
 async function signed(file){return verify(await json(root+file+'.json'))}
 async function show(){
  const id=++request,z=selected,t=Number(hour.value)
  renderHeader()
  out.replaceChildren()
  if(!z||!t||!index)return
  const path='forecast-'+t,graded=index.outcomes.includes(t)
  const available=index.comparisons?.includes(t)
  E(out,'p','Checking signed records…')
  async function get(kind){
   const file=await json(root+path+'-'+kind+'.json')
   const d=record(await verify(file),t,kind)
   return kind==='issue'?{...d,digest:await digest(file.message)}:d
  }
  const [a,b,c]=await Promise.allSettled([get('issue'),graded?get('outcome'):null,available?signed(path+'-comparison'):null])
  if(id!==request||!panel.open)return
  const issue=a.value,result=b.value
  const events=result?eventsIn(z,result):null
  out.replaceChildren()
  const resultBox=E(out,'div')
  resultBox.className='actual'
  E(resultBox,'small','USGS  /  '+utc(t)+' – '+utc(t+3600).slice(11))
  E(resultBox,'strong',events?(events.length?events.length+' qualifying earthquake'+(events.length===1?'':'s'):'No qualifying earthquake'):
    graded?'Outcome could not be verified':Date.now()/1000>=t+90000?'Outcome unavailable · refresh the index':'Outcome pending · checked after '+utc(t+90000))
  if(events){
   for(const [key,at,lon,lat,m] of events){
    const link=E(resultBox,'a','M'+m+' · '+utc(at)+' · '+lat+'°, '+lon+'° · '+key)
    link.href='https://earthquake.usgs.gov/earthquakes/eventpage/'+key
    link.target='_blank';link.rel='noopener noreferrer'
   }
   E(resultBox,'small','Signed catalog snapshot · checked '+utc(result.checked))
  }
  const row=E(out,'div');row.className='triad'
  const echo=card(row,'Echo ODINTHOR')
  if(z.i==null)E(echo,'p','Outside Echo’s scoring geometry')
  else if(!issue)E(echo,'p','Forecast could not be verified')
  else{
   const r=issue.rows[z.i]
   forecast(echo,r.prob.odin,r.flag,events,issue.issued)
   E(echo,'p','Historical rate '+pct(r.prob.rate)+' · clustering '+pct(r.prob.cluster))
   E(echo,'small','Saturation '+(100*r.sat).toFixed(1)+'%'+(r.sat===0?' · check soil coverage':'')+' · flag at 80%')
  }
  const cards=models.map((_,i)=>card(row,i?'Jason’s Model 2':'Jason’s Odin-Thor'))
  E(out,'p','Each flag follows its own model rule. Missing forecasts are unscored. The event record is independent of the flags.')
  for(const box of cards)E(box,'p','Checking forecast…')
  const files=available?[c.value,c.value]:await participantFiles(json,verify,siteKey,t,issue)
  if(id!==request||!panel.open)return
  for(const [i,key] of models.entries()){
   const box=cards[i]; box.lastElementChild.remove()
   try{
    const r=files[i]===null?null:partner(files[i],t,z,key)
    if(r){
     forecast(box,r.probability,r.flag,events,r.issued)
     E(box,'p','Revision '+r.revision)
     E(box,'small','Site receipt '+utc(r.received))
    }else{
     E(box,'p','No matching forecast')
     E(box,'small',key==='jason-model-2'?'A mapped zone or magnetic flag supplies no hourly probability.':'A separate signed submission is required for this area and hour.')
    }
   }catch{E(box,'p','Submission could not be verified')}
  }
 }
 async function load(previous){
  const seq=++session
  request++;index=null
  hour.replaceChildren();out.replaceChildren();renderHeader()
  hour.disabled=reload.disabled=true
  E(out,'p','Finding published forecast hours…')
  try{
   const d=await json(root+'forecast-index.json')
   if(seq!==session)return
   const valid=l=>Array.isArray(l)&&l.length<=150000&&l.every(t=>Number.isSafeInteger(t)&&t>0&&t%3600===0&&t<Date.now()/1000+1801)
   if(!valid(d.issues)||!d.issues.length||!valid(d.outcomes)||('comparisons' in d&&!valid(d.comparisons)))throw Error()
   const graded=new Set(d.outcomes)
   const times=[...new Set(d.issues)].sort((a,b)=>b-a)
   index=d
   for(const t of times)option(hour,t,utc(t).slice(0,16)+(graded.has(t)?' · outcome listed':' · ungraded'))
   const choice=times.includes(previous)?previous:(times.find(t=>graded.has(t))||times[0])
   hour.value=String(choice);hour.disabled=false
   show()
  }catch{
   if(seq===session){out.replaceChildren();E(out,'p','Forecast archive unavailable. No results inferred. Retry with Refresh.')}
  }finally{if(seq===session)reload.disabled=false}
 }
 function open(z,all=[]){
  selected=items.find(item=>item.id===z?.id);overlap=all;fill()
  if(dlg.open)dlg.close()
  if(!panel.open)panel.showModal()
  panel.scrollTop=0
  load(Number(hour.value));update(true)
 }
 panel.onclose=()=>{if(!panel.open){request++;session++}}
 reload.onclick=()=>{load(Number(hour.value));update(true)}
 picker.onchange=()=>{selected=items.find(z=>z.id===picker.value);overlap=[];show()}
 hour.onchange=show
 button.onclick=()=>open(selected)
 if(g?.scene){
  // Reuse the globe's tap/drag, embed lock, animation and quake picking.
  const select=g.select.bind(g),pick=g.pick.bind(g)
  g.select=(s,fly)=>{
   select(s,fly)
   if(s?.type==='zone'&&document.documentElement.dataset.view==='echo'){
    const z=items.find(z=>z.i!=null&&z.name===s.name)
    if(z)open(z)
   }
  }
  g.pick=(x,y,touch)=>{
   const view=document.documentElement.dataset.view
   if((view==='model-2'&&g.scene.children.some(o=>o.name==='Jason Bell · Odin Grid'&&o.children.some(l=>l.name==='Zones'&&l.visible)))||
      (view==='echo'&&g.layers.zones)){
    const p=surface(g.camera,2*x/g.width-1,1-2*y/g.height)
    const hits=p?items.filter(z=>(view==='echo')===(z.i!=null)&&z.contains(p)):[]
    if(hits.length){
     pick(x,y,touch)
     if(!panel.open&&g.selected?.type!=='quake')open(hits[0],hits)
     return
    }
   }
   pick(x,y,touch)
  }
 }
 return {sync,openGrid(name){const z=items.find(z=>z.i==null&&z.name===name);if(z)open(z)}}
}

export function tracker({add,section,body,json,stamp,flare}){
 const timeline=section(body,'Flare & arrival tracker',location.hash==='#solar-events')
 const impacts=section(body,'Earth response · paired observations')
 let active=false
 async function load(){
  if(active||document.hidden)return
  active=true
  try{
   const d=await json('/globe/data/solar-events.json')
   const recent=Date.now()-Date.parse(d.updated_utc)<600000
   const fresh=k=>recent&&['ok','cached'].includes(d.sources[k].status)
   const current=fresh('latest')&&d.latest?.active
   const f=d.flares[0]
   const state=current?'Flare underway':fresh('latest')&&d.latest?.end_utc?'No ongoing flare reported':'Flare status unavailable'
   flare.textContent=state+'\n'+(d.goes?'GOES X-rays '+d.goes.flare_class+' · '+stamp(d.goes.time_utc):'X-rays unavailable')+(f?'\nLatest reported peak '+(f.flare_class||'pending')+' · '+f.time_utc:'')
   const badge=document.querySelector('#grid-link')
   if(badge)badge.textContent='Odin Grid · '+state+' ↗'
   timeline.querySelector('div')?.remove()
   let out=add(timeline,'div')
   add(out,'small','Updated '+stamp(d.updated_utc)+' · '+Object.entries(d.sources).map(([k,v])=>k+' '+v.status).join(' · '))
   add(out,'p','Flare radiation reaches Earth as GOES detects it. A separate plasma eruption may send a shock. A forecast time passing does not confirm impact.')
   add(out,'strong','NASA DONKI · Earth shock estimates')
   let future=d.arrivals.filter(e=>Date.parse(e.time_utc)>Date.now())
   if(!fresh('donki'))add(out,'p','Current forecasts unavailable')
   else if(!future.length)add(out,'p','No upcoming estimate in the retrieved runs.')
   for(let e of d.arrivals){
    let item=section(out,(Date.parse(e.time_utc)<=Date.now()?'Past estimate · ':'Estimate · ')+e.time_utc)
    add(item,'p','Run '+e.id+' · issued '+e.issued_utc)
    for(let x of e.inputs||[])add(item,'p','Source CME · '+x.start_utc+' · '+(x.speed??'—')+' km/s at input')
    if(e.minor||e.glancing)add(item,'small',e.minor?'Model suggests minor impact':'Model suggests a glancing blow')
    const near=d.alerts.filter(a=>Math.abs(Date.parse(e.time_utc)-Date.parse(a.time_utc))<10800000)
    if(Date.parse(e.time_utc)<Date.now()&&fresh('alerts'))add(item,'small',near.length+' NOAA geomagnetic bulletins in retrieved records within ±3 h. Timing alone cannot verify arrival.')
    if(e.link?.startsWith('https://ccmc.gsfc.nasa.gov/DONKI/')){let a=add(item,'a','NASA model run ↗');a.href=e.link;a.target='_blank';a.rel='noopener'}
   }
   add(out,'small','Multiple runs can describe the same shock. No flare association assumed.')
   add(out,'strong','NOAA · observed geomagnetic alerts')
   if(!d.alerts.length)add(out,'p','No reports available')
   for(let e of d.alerts)add(section(out,e.time_utc+' · '+e.title),'p',e.message)
   let list=section(out,'GOES · '+d.flares.length+' recent flares')
   for(let e of d.flares)add(list,'p',(e.flare_class||'pending')+' · '+e.time_utc+'\nStart '+e.begin_utc+'\nEnd '+(e.end_utc||'unreported'))
  }catch{flare.textContent='Flare tracker unavailable';timeline.querySelector('div')?.remove();const a=document.querySelector('#grid-link');if(a)a.textContent='Odin Grid · tracker unavailable'}
  active=false
 }
 async function effects(){
  try{
   let d=await json('/globe/data/solar-effects.json')
   impacts.querySelector('div')?.remove()
   const out=add(impacts,'div')
   add(out,'small','Updated '+stamp(d.updated_utc))
   for(let row of d.rows){add(out,'strong',row.test);add(out,'p',row.result);add(out,'small',row.limits)}
   for(let e of d.events){
    const item=section(out,e.flare+' · '+e.peak_utc)
    for(let [k,title] of [['quakes','M5+'],['kp','Kp'],['dst','Dst nT']])add(item,'p',title+' · '+(e['pre_'+k]??'—')+' → '+(e['post_'+k]??'—'))
   }
  }catch{impacts.querySelector('div')?.remove();add(impacts,'div','Response data unavailable')}
 }
 load();effects();setInterval(load,120000);setInterval(effects,900000)
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()})
 return ()=>{load();effects()}
}

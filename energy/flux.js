function showEnergy(){
 const good=o=>o?.active&&ok(o)&&num(o.proton_speed)&&o.proton_speed>0&&o.proton_speed<5000&&num(o.proton_density)&&o.proton_density>0&&o.proton_density<5000
 const candidate=[wind,...backupWind].filter(good).sort((a,b)=>when(b)-when(a))[0]
 wind=candidate;windFresh=!!candidate
 const flux=o=>8.3631096e-10*o.proton_density*o.proton_speed**3
 const title=$('#energyNow'),chart=$('#flow'),g=chart.getContext('2d')
 g.clearRect(0,0,540,116)
 title.textContent=windFresh?'L1 wind · '+Math.round(wind.proton_speed)+' km/s · '+flux(wind).toPrecision(3)+' mW/m²':'L1 wind · unavailable'
 $('#energyFacts').textContent=windFresh?'Upstream proton kinetic energy flux · '+(wind.source||'NOAA')+' · '+iso(when(wind)).slice(11,16)+' UTC · dynamic pressure '+(1.67262192e-6*wind.proton_density*wind.proton_speed**2).toFixed(2)+' nPa':'Waiting for a valid NOAA sample less than 15 minutes old.'
 const samples=(wx[6]||[]).filter(o=>good(o)&&age(o)>=0).sort((a,b)=>when(a)-when(b))
 chart.hidden=samples.length<2
 if(!chart.hidden){
 let top=Math.max(...samples.map(flux))*1.15
 g.font='19px system-ui';g.fillStyle='#9dbbd0';g.fillText('15 min ago',8,111);g.fillText('Now',485,111)
 g.strokeStyle='#314957';for(let y of [10,48,86]){g.beginPath();g.moveTo(8,y);g.lineTo(532,y);g.stroke()}
 let last=0;g.beginPath()
 for(const o of samples){let xx=532-age(o)*524/15,yy=86-flux(o)/top*76;if(when(o)-last>100000)g.moveTo(xx,yy);else g.lineTo(xx,yy);last=when(o)}
 g.lineWidth=3;g.strokeStyle='#ffbd63';g.stroke()
 }
}
let backupWind=[]
async function fallbackWind(){
 try{
 const r=await fetch('/globe/data/l1.json',{cache:'no-store',signal:AbortSignal.timeout(9000)})
 const d=await r.json()
 backupWind=r.ok&&Math.abs(Date.now()/1000-d.at)<360?Object.values(d.data).map(x=>x.wind_1m).filter(Boolean):[]
 }catch{backupWind=[]}
 report()
}

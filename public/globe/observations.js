(()=>{
const root="https://services.swpc.noaa.gov/", paths=["json/goes/primary/xrays-1-day.json","json/rtsw/rtsw_wind_1m.json","products/noaa-planetary-k-index.json"]
const at=o=>Date.parse(/Z$|[+-]\d\d:\d\d$/.test(o.time_tag)?o.time_tag:o.time_tag+"Z")
const stamp=o=>new Date(at(o)).toISOString().slice(11,16)
const cls=f=>{let i=Math.min(4,Math.max(0,Math.floor(Math.log10(f))+8));return "ABCMX"[i]+(f/10**(i-8)).toFixed(1)}
const put=(k,v)=>{let el=document.getElementById("s-"+k)||document.querySelector('[data-k="'+k+'"]');if(el)el.textContent=v??"—"}
let data=[],busy=false
function display(){
 const readings=data.map((arr,i)=>(arr||[]).filter(o=>{let age=(Date.now()-at(o))/60000;return age>=-2&&age<=[1440,15,390][i]&&[o.energy==="0.1-0.8nm"&&Number.isFinite(o.flux)&&o.flux>0,o.active&&Number.isFinite(o.proton_speed)&&o.proton_speed>0&&o.proton_speed<5000&&Number.isFinite(o.proton_density)&&o.proton_density>0&&o.proton_density<5000,Number.isFinite(o.Kp)&&o.Kp>=0&&o.Kp<=9][i]}).sort((a,b)=>at(b)-at(a)))
 let [xs,[w],[k]]=readings,x=xs[0];if(x&&Date.now()-at(x)>900000)x=null
 put("flare",x?cls(x.flux):null);put("flux",x?x.flux.toExponential(2)+" W/m²":null)
 put("peak",x&&xs.length>=1380&&Date.now()-at(xs.at(-1))>=23.9*3600000?cls(Math.max(...xs.map(o=>o.flux))):null)
 put("speed",w?Math.round(w.proton_speed)+" km/s":null);put("density",w?w.proton_density.toFixed(2)+" p/cm³":null);put("kp",k?k.Kp.toFixed(2):null)
 document.getElementById('swpc-time').textContent="NOAA · UTC  "+['X-ray','L1','Kp'].map((n,i)=>n+' '+([x,w,k][i]?stamp([x,w,k][i]):'unavailable')).join('  ·  ')
}
async function load(){if(busy)return;busy=true;data=await Promise.all(paths.map(async p=>{try{let r=await fetch(root+p,{cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(12000)});if(!r.ok)return [];let rows=await r.json();return Array.isArray(rows)?rows.filter(o=>o&&o.time_tag):[]}catch{return []}}));busy=false;display()}
load();setInterval(load,60000);setInterval(display,15000);document.addEventListener('visibilitychange',()=>{if(!document.hidden){display();load()}})
})()

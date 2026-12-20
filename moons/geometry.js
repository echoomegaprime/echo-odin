function eventAt(k,t){
 let o=db[k];if(!o?.r)return ''
 let x=sample(k,t);if(!x)return ''
 let date=new Date(t*1000),p=A.HelioVector(o.group,date),e=A.HelioVector('Earth',date)
 let rad=+(parameters[o.group]?.[1]||1188.3),mr=Number(o.r[18]?.[3])||0
 function dir(v){let b=A.RotateVector(A.Rotation_EQJ_ECL(),v);return [b.x,b.y,b.z].map(n=>n*au)}
 let a=dir(p),earth=dir(e).map((v,j)=>v-a[j])
 function project(v){
 let l=Math.hypot(...v),z=x.reduce((s,n,j)=>s+n*v[j],0)/l
 return [z,Math.sqrt(Math.max(0,x.reduce((s,n)=>s+n*n,0)-z*z)),l]}
 let [z,r,l]=project(a),msg=[]
 if(z>0&&r<rad-z*(695700-rad)/l)msg.push('moon center in umbra')
 if(z<0&&mr>0&&r<rad+mr-z*695700/l)msg.push('possible shadow on planet')
 if(o.group!=='Earth'){let [depth,offset]=project(earth);if(offset<rad+mr)msg.push(depth>0?'transit from Earth':'occultation from Earth')}
 return msg.join(' · ')
}
function events(k){
 if(!catalog[k]||!vec[k])return
 let now=Date.now()/1000,end=Math.min(now+86400,vec[k].start+(vec[k].rows.length-1)*vec[k].step),result=[]
 if(end<=now)return
 let prev=''
 for(let t=now;t<end;t+=120){let label=eventAt(k,t);if(label&&prev!==label)result.push((t===now?'Now':iso(t*1000).slice(5,16)+' UTC')+' · '+label);prev=label}
 let box=add('details','')
 add('summary','Eclipses & transits · '+result.length,box)
 add('small','Approximate geometry through '+iso(end*1000)+' UTC · 2-minute samples, spherical bodies, no light-time correction. Short events may be missed. Shadow checks need a measured radius.',box)
 for(let text of result)add('p',text,box)
}
function paint(){
 if(atlas.hidden)return
 let t=Date.now()/1000,cur=sample(chosen,t),r=catalog[chosen],center=panels.indexOf(group)<7?group:'Sun'
 let now=iso(t*1000)+' UTC',w=sky.clientWidth,h=sky.clientHeight,d=Math.min(devicePixelRatio,2)
 if(!w||!h)return
 if(chosen){
 let v=sample(chosen,t-1)
 ui.coords.textContent=cur?Math.round(Math.hypot(...cur)).toLocaleString()+' km from '+center+(v?' · '+Math.hypot(...cur.map((x,j)=>x-v[j])).toFixed(2)+' km/s':'')+' · '+now:'No current vector · catalog only'
 ui.shadow.textContent=cur&&r?eventAt(chosen,t):''
 }else ui.coords.textContent='Choose an object for its data.'
 if(mode==='photo'){portrait.style.transform='translate('+dx+'px,'+dy+'px) scale('+zoomA+')';ui.legend.textContent=db[chosen].name+' · NASA archive · drag to pan, scroll to zoom';return}
 if(sky.width!==Math.round(w*d)||sky.height!==Math.round(h*d)){sky.width=Math.round(w*d);sky.height=Math.round(h*d)}
 ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h)
 let keys=rows(group),valid=keys.map(k=>[k,sample(k,t)]).filter(a=>a[1]),track=mode==='track'&&cur
 let reach=Math.max(1,...valid.map(a=>Math.hypot(...a[1]))),scale=.41*Math.min(w,h)*zoomA/(track?Math.hypot(...cur)*.19:reach)
 let cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch)
 function proj(v){
 let [x,y,z]=track?v.map((n,j)=>n-cur[j]):v
 let f=x*sy+y*cy
 return [w/2+scale*(x*cy-y*sy),h/2-scale*(f*cp-z*sp),f*sp+z*cp]}
 hits=[];ctx.font='12px system-ui'
 function point(v,k,label,c,size){
 let [x,y]=proj(v);if(x<-8||y<-8||x>w+8||y>h+8)return
 ctx.beginPath();ctx.arc(x,y,size,0,2*Math.PI);ctx.fillStyle=c;ctx.fill()
 if(label){ctx.fillStyle=c;ctx.fillText(label,x+size+4,y+4)}
 if(k)hits.push({x,y,k})
 }
 point([0,0,0],null,center,'#f6c780',7)
 let placed=[]
 for(let [k,v] of valid.sort((a,b)=>Number(a[0]===chosen)-Number(b[0]===chosen))){
 let hot=k===chosen,[x,y]=proj(v),label=db[k].name
 let trace=vec[k]
 if(hot||valid.length<=12){
 ctx.beginPath()
 for(let i=0;i<=90;i++){
 let pos=trace?sample(k,trace.start+trace.step*(trace.rows.length-1)*i/90):sample(k,t+i*1200)
 if(pos){let [px,py]=proj(pos);ctx.lineTo(px,py)}
 }
 ctx.strokeStyle=hot?'#dfa95e':'#295662';ctx.lineWidth=hot?1.6:1;ctx.stroke()
 }
 if(!hot&&placed.some(([a,b])=>Math.abs(a-x)<100&&Math.abs(b-y)<17))label=''
 if(label&&x>=0&&x<w&&y>=0&&y<h)placed.push([x,y])
 point(v,k,label,hot?'#ffcf83':'#82ded9',hot?6:3)
 }
 ui.legend.textContent=(track?db[chosen].name+' · targeted':group+' · '+valid.length+'/'+keys.length+' positions')+' · '+(group===panels[9]||group===panels[10]?'SBDB estimates + Horizons':'JPL Horizons')+' · '+now
}
async function open(g,k){
 atlas.hidden=false;group=g;system.value=g;ui.find.value='';atlas.className=innerWidth<=950?'noInfo':''
 yaw=0;pitch=.32;list()
 let first=k||({'Jupiter':'502','Mars':'401','Earth':'301','Saturn':'606','Uranus':'705','Neptune':'801','Pluto':'901','Dwarf planets':'999'})[g]||rows(g)[0]||''
 select(first,!k)
 await load(g);if(group!==g||atlas.hidden)return
 list();if(!chosen&&rows(g).length)select(rows(g)[0],true)
 paint()
}
function zoomBy(f){zoomA=Math.min(mode==='photo'?10:100000,Math.max(mode==='photo'?1:.1,zoomA*f));paint()}
ui.plus.onclick=()=>zoomBy(1.55);ui.minus.onclick=()=>zoomBy(.65)
ui.exit.onclick=()=>{atlas.hidden=true;portrait.removeAttribute('src');dirty=true}
ui.list.onclick=()=>{if(innerWidth<=950&&!atlas.classList.contains('noInfo')){atlas.classList.remove('noList');atlas.classList.add('noInfo')}else atlas.classList.toggle('noList');paint()}
ui.info.onclick=()=>{atlas.classList.toggle('noInfo');if(innerWidth<=950)atlas.classList.add('noList');paint()}
ui.pic.onclick=()=>reset('photo');ui.track.onclick=()=>reset('track');ui.whole.onclick=()=>reset('system')
ui.find.oninput=list;system.onchange=()=>open(system.value)
portrait.onerror=()=>{if(!atlas.hidden&&mode==='photo'){reset('track');ui.pic.hidden=true}}
for(let c of [sky,portrait]){
 c.onwheel=e=>{e.preventDefault();zoomBy(Math.exp(-.002*e.deltaY))}
 c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,0]}
 c.onpointermove=e=>{if(!drag)return
 let x=e.clientX-drag[0],y=e.clientY-drag[1]
 drag=[e.clientX,e.clientY,drag[2]+Math.hypot(x,y)]
 if(mode==='photo'){dx+=x;dy+=y}else{yaw+=x*.008;pitch+=y*.008}paint()}
 c.onpointerup=e=>{if(drag&&drag[2]<7&&c===sky){
 let b=c.getBoundingClientRect(),dist=a=>Math.hypot(a.x-e.clientX+b.left,a.y-e.clientY+b.top)
 let h=hits.sort((a,b)=>dist(a)-dist(b))[0];if(h&&dist(h)<15)select(h.k)}
 drag=null}
 c.onpointercancel=()=>drag=null
}
window.addEventListener('keydown',e=>{if(!atlas.hidden&&e.key==='Escape')ui.exit.click()})
window.addEventListener('resize',()=>{if(innerWidth<=950&&!atlas.classList.contains('noInfo'))atlas.classList.add('noList');paint()})
function launch(){open(panels.includes(data[focus]?.[0])?data[focus][0]:'Jupiter')}
elA('openAtlas').onclick=launch;elA('satLink').onclick=launch
setInterval(paint,1000);setInterval(()=>{if(!atlas.hidden){load(group).then(paint)}},900000)
})()

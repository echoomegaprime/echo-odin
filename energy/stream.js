const beam=document.createElementNS('http://www.w3.org/2000/svg','svg')
beam.id='solarWind';beam.setAttribute('aria-hidden','true')
beam.style.cssText='position:fixed;pointer-events:none;overflow:hidden;z-index:1;display:none'
beam.innerHTML='<g fill="none" stroke-linecap="round"><path stroke="#ffb542" opacity=".18"/><path stroke="#ffca73" stroke-width="2" stroke-dasharray="6 14"/><path stroke="#ffe2a8" stroke-width="1" stroke-dasharray="2 18"/><path stroke="#72e8ff" stroke-width="2"/></g>'
document.body.append(beam)
function solarFrame(){
 const usable=windFresh&&ok(wind)&&$('#windSwitch').checked&&(focus===-1||focus===3)&&Math.abs(epoch+time*day-Date.now())<90000
 beam.style.display='none'
 if(!usable)return
 const rect=el.getBoundingClientRect(),w=rect.width,h=rect.height
 if(!w||!h)return
 const points=bodies.slice(0,4).map(({o,r})=>{let v=o.position.clone().project(C);return [(v.x+1)*w/2,(1-v.y)*h/2,r*h/(2*C.top)]})
 const [sx,sy,sr]=points[0],[ex,ey,er]=points[3],len=Math.hypot(ex-sx,ey-sy),gap=len-sr-er
 if(gap<8)return
 Object.assign(beam.style,{display:'block',left:rect.left+'px',top:rect.top+'px',width:w+'px',height:h+'px'})
 const g=beam.firstChild,paths=g.children
 g.setAttribute('transform','translate('+ex+' '+ey+') rotate('+(Math.atan2(ey-sy,ex-sx)*180/Math.PI)+')')
 const end=-er-3,start=-len+sr,spread=Math.min(10,Math.max(2,er*.5))
 paths[0].setAttribute('d','M'+start+' 0 H'+end)
 paths[0].setAttribute('stroke-width',Math.min(16,3+wind.proton_density*.5))
 for(let i=1;i<=2;i++){
 paths[i].setAttribute('d','M'+start+' 0 L'+end+' '+(i===1?-spread:spread))
 paths[i].style.animationDuration=Math.max(.15,230/wind.proton_speed)+'s'
 }
 paths[3].setAttribute('d','M'+(-er*.52)+' '+(-er*.95)+' Q'+(-er*1.65-6)+' 0 '+(-er*.52)+' '+(er*.95))
}
$('#windSwitch').onchange=()=>{dirty=true}

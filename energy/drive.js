function seek(t){
 time=Math.max(low,Math.min(high,t))
 refresh()
}
function manual(t){pause();liveMode=false;hidden=-1;seek(t)}
function resume(){pause();liveMode=true;hidden=-1;seek((Date.now()-epoch)/day)}
function spin(){
 liveMode=false;play=true;last=performance.now();$('#play').textContent='Pause'
}
const knob=$('#dial')
knob.onpointerdown=e=>{
 const r=knob.getBoundingClientRect()
 knob.setPointerCapture(e.pointerId);pause()
 drag={x:r.left+r.width/2,y:r.top+r.height/2}
 drag.angle=Math.atan2(e.clientY-drag.y,e.clientX-drag.x)
}
knob.onpointermove=e=>{
 if(!drag||!knob.hasPointerCapture(e.pointerId))return
 let a=Math.atan2(e.clientY-drag.y,e.clientX-drag.x),delta=a-drag.angle
 drag.angle=a
 manual(time+Math.atan2(Math.sin(delta),Math.cos(delta))*Number($('#scale').value)/tau)
}
knob.onlostpointercapture=()=>drag=null
knob.onkeydown=e=>{if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();manual(time+(e.key==='ArrowRight'?1:-1)*Number($('#scale').value)/36)}}
$('#timeline').oninput=e=>manual(+e.target.value)
$('#play').onclick=()=>play?pause():spin()
$('#reverse').onclick=()=>{dir*=-1;$('#reverse').textContent=dir===1?'Reverse':'Forward';spin()}
$('#home').onclick=resume
$('#peak').onclick=()=>manual((target().peak-epoch)/day)
$('#watch').onclick=()=>{manual((target().peak-epoch)/day-.11);dir=1;stopAt=time+.22;spin()}
$('#next').onclick=()=>{let i=events.findIndex(e=>e.peak>epoch+time*day+60000);$('#event').value=Math.max(0,i);$('#peak').click()}
$('#scrub').oninput=e=>manual((target().peak-epoch+Number(e.target.value)*60000)/day)
$('#close').onclick=()=>{hidden=+$('#event').value;eye.hidden=true}
$('#event').value=Math.max(0,events.findIndex(e=>e.peak>Date.now()))

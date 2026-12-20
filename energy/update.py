from pathlib import Path
p=Path('preview/globe/solar/index.html')
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
once('#dial,#scale,#eye,#linkWx','#linkWx')
once('<div id=dial title=', '<div id=dial tabindex="0" role="button" aria-label="Crank with left or right arrow" style="touch-action:none;cursor:grab" title=')
once('<section hidden><button id=play>', '<style>#eye:not([hidden]){display:block!important;z-index:12}#eye[hidden]{display:none!important}#eclipse{position:static;width:100%;height:auto}#scrub{width:100%}#loc{font-size:12px}body:has(#eye:not([hidden])) #weather{display:none}</style><section><button id=play>')
once('Reconstructed mechanism · UTC locked','Turn the brass dial or use ← → · Now restores live UTC')
once("function seek(){time=(Date.now()-epoch)/day;refresh()}",Path('energy/drive.js').read_text())
once('eye.hidden=true;let j=-1;draw()',"""let j=events.findIndex(e=>Math.abs(e.peak-(+date))<=14400000)
eye.hidden=j<0||j===hidden
$('#weather').hidden=!liveMode
draw()""")
once("$('#copy').textContent='UTC clock", "$('#copy').textContent=(liveMode?'Live UTC':'Calculated UTC · live wind hidden')+'")
once("$('#now').onclick=()=>{seek((Date.now()-epoch)/day);liveMode=true;", "$('#now').onclick=()=>{resume();")
once('const usable=windFresh','const usable=liveMode&&windFresh')
a=s.index('function tick(){if(document.getElementById(\'atlas\')')
b=s.index('\n',a)
s=s[:a]+"""function tick(t){
 requestAnimationFrame(tick)
 if(document.getElementById('atlas')?.hidden===false||document.hidden){last=t;return}
 if(play&&!liveMode){
 time+=Math.max(0,Math.min(100,t-last))/1000*(stopAt!==null?.009:dir*Number($('#rate').value))
 if(stopAt!==null&&time>=stopAt){time=stopAt;pause()}
 if(time<=low||time>=high){time=Math.max(low,Math.min(high,time));pause()}
 dirty=true
 }
 last=t
 if(dirty||liveMode&&Math.abs(epoch+time*day-Date.now())>=1000){if(liveMode)time=(Date.now()-epoch)/day;refresh();dirty=false}
}"""+s[b:]
p.write_text(s)
once('<b>ODIN<span','<b>ODIN <span')
once('#jump b{letter-spacing:1px}', '#jump b{display:inline-flex;gap:.47em;letter-spacing:1px}#jump b span{display:block}@media(max-width:400px){#jump{gap:7px;font-size:10.5px}#jump b{letter-spacing:.5px}}@media(max-width:335px){#jump{gap:5px;font-size:10px}}')
s=s.replace('ODINTHOR Earth','ODIN THOR Earth').replace('ODINTHOR · ORBITS','ODIN THOR · ORBITS').replace('aria-label="ODINTHOR"','aria-label="ODIN THOR"')
p.write_text(s)

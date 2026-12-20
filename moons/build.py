from pathlib import Path
import json
import subprocess
s=subprocess.check_output(['git','show','90b4c82ae7fb7d5c8dba319b40e3010b8662f95e:public/globe/solar/index.html']).decode()
Path('../preview/globe/solar').mkdir(exist_ok=True,parents=True)
s=s.replace('<button id=earthview>', '<button id=openAtlas>Moons &amp; belts</button><button id=earthview>').replace('<p id=calc>','<button id=satLink>Explore moons ↗</button><p id=calc>').replace('let n=data[i][0],params=parameters[n]',"document.getElementById('satLink').hidden=i<3||i===4;let n=data[i][0],params=parameters[n]")
assert 'id=satLink' in s
js=Path('atlas.js').read_text()+Path('geometry.js').read_text()
js=js.replace('for(let g of panels)',Path('supplements.js').read_text()+'\n'+Path('history.js').read_text().replace('__FLY__',Path('flybys.json').read_text())+'\nfor(let g of panels)')
js=js.replace('__MOONS__',Path('moons.json').read_text()).replace('__IMAGES__',Path('selected.json').read_text()).replace("ui.record.hidden=!d.facts;paint()","ui.record.hidden=!d.facts;events(k);paint()")
js=js.replace("if(k&&!obj.belt&&!obj.ship)","""historyPlot(k)
 if(other[obj?.name])add('button','Explore moons of '+obj.name).onclick=()=>open(obj.name)
 if(obj?.note){add('p',obj.note);add('small','NASA reference only. No verified present-day vector loaded.');ui.track.disabled=true}
 if(k&&!obj.belt&&!obj.ship&&!obj.note)""")
js=js.replace("portrait.src='/globe/solar-atlas/'+k+", "portrait.src='/globe/solar-atlas/'+(obj.note?other[group][0]:k)+")
js=js.replace("reset(initial||!k?","reset((initial&&!obj?.note)||!k?").replace("if(mode==='photo'){portrait.style", "if(db[chosen]?.note&&mode!=='photo'){ctx.clearRect(0,0,sky.width,sky.height);hits=[];ui.legend.textContent=db[chosen].name+' · NASA reference only · '+db[chosen].note;return}\n if(mode==='photo'){portrait.style")
js=js.replace("db[chosen].name+' · NASA archive", "(db[chosen].note?group+' system':db[chosen].name)+' · NASA archive")
js=js.replace("if(!initial){atlas", "if(!initial||db[k]?.note){atlas").replace("ui.track.disabled=!k","ui.track.disabled=!k||k==='635'")
js=js.replace("if(r){\n let p=", "if(k==='635')add('p','Horizons limits the Daphnis trajectory to the Cassini observation period. No current position plotted.')\n if(r){\n let p=")
s=s.replace("function tick(){if(dirty","function tick(){if(document.getElementById('atlas')?.hidden===false){requestAnimationFrame(tick);return}if(dirty")
Path('../preview/globe/solar/index.html').write_text(s+Path('atlas.html').read_text()+'<script>'+js+'</script>')

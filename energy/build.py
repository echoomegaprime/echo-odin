from pathlib import Path
import subprocess
for solar in [False,True]:
 f='globe/'+('solar/' if solar else '')+'index.html'
 s=subprocess.check_output(['git','show','829992a:public/'+f]).decode()
 def once(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 once('#dial,#flow,#scale' if solar else '#weather #flow,#weather #linkWx','#dial,#scale' if solar else '#weather #linkWx')
 once('SPACE WEATHER</summary>','''SPACE WEATHER<span id=energyNow style="display:block;font:12px/1.55 system-ui;color:#ffcc80">L1 wind · connecting</span></summary>
 <style>#weather #flow{position:static;width:100%;height:auto;display:block}#weather #flow[hidden]{display:none}#energyFacts{font:12px/1.5 system-ui;color:#9fe6e5}#windSwitch{width:auto}@keyframes windDrift{to{stroke-dashoffset:-20}}@media(prefers-reduced-motion:no-preference){#solarWind path[stroke-dasharray]{animation:windDrift .6s linear infinite}}#labels{z-index:2}body:has(#atlas:not([hidden])) #solarWind,body:has(#odin:not([hidden])) #solarWind{display:none!important}</style>
 <div id=energyFacts></div><canvas id=flow width=540 height=116 hidden></canvas>'''+('''<label><input type=checkbox id=windSwitch checked> Sun → Earth · wind indicator</label><small style="display:block">Direction graphic · motion follows L1 speed, width follows density. No measured impact or CME trajectory.</small>''' if solar else ''))
 once('<canvas id=flow width=540 height=116></canvas>','')
 once('function report(){',Path('energy/flux.js').read_text()+'function report(){')
 once('windFresh=!!ok(wind)','showEnergy()')
 once("$('#updateWx').onclick=updateWx;", "setInterval(fallbackWind,60000);fallbackWind();$('#updateWx').onclick=updateWx;")
 if solar:
  once('function solarFrame(){}',Path('energy/stream.js').read_text())
  once('if(stream3.visible){ctx.fillStyle', 'if(false){ctx.fillStyle')
  s='\n'.join(line for line in s.split('\n') if not line.startswith('if(false){ctx.fillStyle') and line!='const stream3={visible:false}')
 else:
  once('box.ontoggle=()=>{if(box.open)updateWx()};setInterval(()=>{if(box.open)updateWx()},60000);setInterval(()=>{if(box.open)report()},15000)','box.ontoggle=()=>{if(box.open)updateWx()};updateWx();setInterval(updateWx,60000);setInterval(report,15000)')
 (Path('preview')/f).write_text(s)
exec(Path('energy/update.py').read_text())
p=Path('preview/globe/watch/index.html')
s=subprocess.check_output(['git','show','829992a:public/globe/watch/index.html']).decode()
s=s.replace('<details id="experiment"',Path('energy/global.html').read_text()+'<details id="experiment"').replace(' if(!d.scored)',Path('energy/audit.js').read_text()+' if(!d.scored)')
assert 'Zone audit' in s
p.write_text(s)

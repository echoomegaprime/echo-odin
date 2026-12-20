from pathlib import Path
import subprocess
base=Path('protect')
def original(f):return subprocess.check_output(['git','show','45dd267:'+f]).decode()
def inject(s,anchor,extra):
 assert s.count(anchor)==1,anchor
 return s.replace(anchor,extra+anchor)
page=original('public/globe/watch/index.html')
panel=original('protect/panel.html')
js=original('protect/safety.js')
new=inject(panel,'<details><summary>Family check-in',(base/'network.html').read_text())
new=new.replace('No background push, automated calls or SMS.','Use Background weather alerts below for closed-tab delivery.').replace('Closing it stops monitoring.','Closed-tab alerts require separate enrollment below.')
code=inject(js,'function refresh(){',(base/'network.js').read_text())
code=inject(code,' places.delete(key);',""" if(read('point')===key&&read('device')){$('network').open=true;statusPush('Stop background alerts before removing this point.');return}
 """).replace('function hint(){','function hint(){options();')
code=code.replace("const sel=$('pushPoint'),previous=","const sel=$('pushPoint'),previous=")
code=code.replace(" const r=await fetch('https://gis.fema.gov"," let d,source\n for(const name of ['OpenShelters','FEMA_NSS'])try{\n const r=await fetch('https://gis.fema.gov").replace("/NSS/OpenShelters/FeatureServer","/NSS/'+name+'/FeatureServer").replace("timeout(15000)})\n if(!r.ok)throw Error()\n const d=await r.json()", "timeout(7000)})\n if(!r.ok)throw Error()\n d=await r.json()").replace(' const rows=d.features.map(f=>f.attributes)'," source=name;break\n }catch{}\n if(!source)throw Error()\n const rows=d.features.map(f=>f.attributes)").replace("clock(shelterTime)+' · '","clock(shelterTime)+' · '+source+' · '")
new=new.replace('<a href="https://www.shakealert.org/">ShakeAlert early warning information ↗</a>', '<a href="https://www.usgs.gov/programs/earthquake-hazards/be-shakealertr-safe" id="officialEEW">Set up official phone alerts in California, Oregon or Washington ↗</a>').replace('No direct ShakeAlert delivery.', 'ODIN THOR does not deliver ShakeAlert warnings. The USGS reports here describe earthquakes already detected.')
assert panel in page and js in page
page=page.replace(panel,new).replace(js,code)
worker=original('protect/offline.js').replace('odin-plan-v1','odin-plan-v2')
worker=inject(worker,' const pages=await',""" const challenge=e.notification.data?.challenge
 if(challenge){
 const open=await self.clients.matchAll({type:'window',includeUncontrolled:true})
 for(const p of open)if(p.url.split('#')[0]===url){p.postMessage({challenge});return p.focus()}
 return self.clients.openWindow(url+'#verify='+encodeURIComponent(challenge))
 }
""")+(base/'push.js').read_text()
for name,s in [('panel.html',new),('safety.js',code),('offline.js',worker)]:(base/name).write_text(s)
for name,s in [('index.html',page),('offline.js',worker)]:Path('preview/globe/watch',name).write_text(s)
src=original('site_runtime/serve.py')
src=inject(src,'        if handle_mcp(','''        if self.path == "/watch-device":
            from notice import dispatch
            return dispatch(self)
''')
Path('preview/serve.py').write_text(src)

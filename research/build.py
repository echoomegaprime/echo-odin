from pathlib import Path
import subprocess
s=subprocess.check_output(['git','show','b3ad674:public/globe/watch/index.html']).decode()
assert s.count('<main>')==1
Path('../preview/globe/watch/index.html').write_text(s.replace('<main>','<p><a href="#lab">Research lab · model tests, radar, buoys and aftershock outlooks ↓</a></p><main>').replace('</main>','</main>'+Path('panel.html').read_text()))
p=Path('../preview/globe/watch/index.html')
s=p.read_text()
def change(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new)
change(' if(!d.scored)',""" if(d.audit){
 line(res,'Latest snapshot age at issue '+d.sourceAge+'s · '+d.overdue+' zone-hours overdue · '+d.late+' scored late')
 line(res,'USGS recheck 7 days after close · '+d.audit.rechecked+' zone-hours reviewed · '+d.audit.revised+' outcomes changed · '+d.audit.outstanding+' due. Original scores stay fixed.')
 }
 if(!d.scored)""")
change('<div id=nws>',"""<label style="display:block;margin:8px 0"><input type="checkbox" id="keepArea" style="width:auto"> Remember this filter on this device</label>
<small id="filterNote">Text matches only. Check official alerts for your exact location.</small><div id=nws>""")
change(" add(box,'p',rows.length+' matching notices · expand for instructions')",""" const rank={Extreme:0,Severe:1,Moderate:2,Minor:3}
 rows.sort((a,b)=>(rank[a[2]]??4)-(rank[b[2]]??4)||a[3]-b[3])
 add(box,'p',rows.length+' matching notices · highest severity first'+(by('filter').value.trim()?' · filter active':''))
 if(by('filter').value.trim()){
 let clear=add(box,'button','Show all US notices')
 clear.onclick=()=>{by('filter').value='';by('keepArea').checked=false;saveFilter();render('nws')}
 if(!rows.length)add(box,'strong',' No text matches. This does not establish safety.')
 }""")
change("by('filter').oninput=()=>render('nws')","""const pref='odin.nws.filter',filterInput=by('filter'),remember=by('keepArea')
 try{filterInput.value=localStorage.getItem(pref)||'';remember.checked=!!filterInput.value}catch{}
 function saveFilter(){
 try{if(remember.checked)localStorage.setItem(pref,filterInput.value);else localStorage.removeItem(pref)}
 catch{remember.checked=false;by('filterNote').textContent='Storage unavailable. Check your browser settings.'}
 }
 remember.onchange=saveFilter
 filterInput.oninput=()=>{saveFilter();render('nws')}""")
p.write_text(s)
earth=subprocess.check_output(['git','show','3c1d5bb:public/globe/index.html']).decode()
assert earth.count('</body>')==1
Path('../preview/globe/index.html').write_text(earth.replace('</body>',Path('../prospective/status.html').read_text()+'</body>'))
safe=Path('../protect')
s=p.read_text().replace('It does not send emergency notifications.', 'Optional notices work only while this page is open.').replace('<details id="experiment"',(safe/'panel.html').read_text()+'<details id="experiment"').replace('</script></html>','</script><script>'+ (safe/'safety.js').read_text()+'</script></html>')
assert s.count('id="protect"')==1 and 'function nearby' in s
p.write_text(s)
p.with_name('offline.js').write_bytes((safe/'offline.js').read_bytes())
e=Path('../preview/globe/index.html')
e.write_text(e.read_text().replace('Hazards &amp; spacecraft ↗','Hazards &amp; spacecraft ↗</a> · <a href="/globe/watch/#protect" target="_top">My safety desk ↗'))

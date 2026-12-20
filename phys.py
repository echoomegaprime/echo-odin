import requests,html,re,json,time
from pathlib import Path
s=requests.get('https://ssd.jpl.nasa.gov/planets/phys_par.html',timeout=12).text
out={}
for r in re.findall('<tr.*?</tr>',s,re.S)[2:10]:
 row=[' '.join(html.unescape(re.sub('<[^>]*>',' ',c)).split()).split(' [')[0] for c in re.findall('<td.*?</td>',r,re.S)]
 assert len(row)==11
 out[row[0]]=row[1:]
print(out)
assert len(out)==8
Path('physical.json').write_text(json.dumps(out))
for n,k in zip(['Sun','Mercury','Venus','Earth','Moon','Mars','Jupiter','Saturn','Uranus','Neptune'],[10,199,299,399,301,499,599,699,799,899]):
 try:
  d=requests.get('https://ssd.jpl.nasa.gov/api/horizons.api',params={'format':'json','COMMAND':str(k),'MAKE_EPHEM':'NO','OBJ_DATA':'YES'},timeout=12).json()['result']
  assert n.lower() in d.lower() and len(d)<16000
  Path('facts-'+n+'.txt').write_text(d.strip('* \n'))
  print(n,len(d))
 except Exception as e:print(n,type(e).__name__)
 time.sleep(.3)

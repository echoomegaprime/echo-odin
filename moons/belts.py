import requests,json,time
from pathlib import Path
o={}
for cls in ['MBA','TNO']:
 q=dict(fields='full_name,a,e,i,per,diameter,H,epoch,ma,om,w',limit=300,sort='H')
 q.update({'sb-class':cls,'sb-cdata':json.dumps({'AND':['H|LT|18']},separators=(',',':'))})
 r=requests.get('https://ssd-api.jpl.nasa.gov/sbdb_query.api',params=q,timeout=25)
 print(r.status_code,r.text[:320]);d=r.json()['data'];assert len(d)>10
 o[cls]=[row for row in d if all(row[x]!=None for x in [1,2,3,4,7,8,9,10]) and float(row[2])<1]
 time.sleep(.5)
p=Path('../public/globe/data/belts.tmp')
p.write_text(json.dumps(dict(at=time.time(),data=o)));p.replace(p.with_suffix('.json'))

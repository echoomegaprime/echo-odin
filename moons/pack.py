import json,os,time
from pathlib import Path
root=Path('../public/globe/data')
db=json.load(open('moons.json'))
groups={}
for f in root.glob('orbit-*.json'):
 k=f.stem[6:];d=json.load(open(f));d.pop('facts',None)
 if d['start']+(len(d['rows'])-1)*d['step']<time.time():continue
 groups.setdefault(db[k][0] if k in db else 'Sun',{})[k]=d
for name,g in groups.items():
 print(name,len(g))
 file=root/('system-'+name+'.json')
 temp=file.with_suffix('.new'+str(os.getpid()))
 temp.write_text(json.dumps(g,separators=(',',':')));temp.replace(file)

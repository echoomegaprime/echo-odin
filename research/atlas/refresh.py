"""Validate public observations. Retain only one day of timestamped frames."""
from pathlib import Path
import time,sys,os,json,math,importlib,tempfile,re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
cfg={'air':(240,420),'sea':(120,900),'cam':(3600,86400),'fire':(1800,86400),'field':(300,1200),'quake':(300,86400)}
def link(v):
    p=urlparse(v)
    return p.scheme=='https' and p.hostname and not p.username and not p.password and len(v)<600
def save(path,d):
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        json.dump(d,f,separators=(',',':'),ensure_ascii=False,allow_nan=False)
    os.chmod(f.name,0o644)
    os.replace(f.name,path)
def frame(out,key,d,now,historic=False):
    assert link(d['url'])
    rows=[]
    for row in d['rows']:
        if len(row) not in (5,6):continue
        lat,lon,label,detail,t=row[:5]
        if not all(isinstance(x,(float,int)) and math.isfinite(x) for x in (lat,lon,t)):continue
        if abs(lat)>90 or abs(lon)>180 or not now-172800<t<=now+60:continue
        a=[round(lat,5),round(lon,5),str(label)[:125],str(detail)[:280],int(t)]
        if len(row)==6 and row[5] and link(row[5]):a.append(row[5])
        if key!='cam' or len(a)==6:rows.append(a)
    if not rows:raise ValueError('empty observations')
    rows.sort(key=lambda x:-x[4])
    stamp=rows[0][4] if historic else now
    payload={k:d[k] for k in ('source','url','coverage')}
    payload.update(rows=rows,at=stamp,latest=rows[0][4],key=key)
    save(out/f'{key}-{stamp}.json',payload)
    print(key,len(rows),'newest age',now-rows[0][4],flush=True)
def refresh(out,key):
    now=int(time.time())
    interval,limit=cfg[key]
    meta=out/(key+'.json')
    old=json.loads(meta.read_text()) if meta.exists() else {}
    if 0<=now-old.get('checked',0)<interval-12:return
    error=False
    try:
        module=importlib.import_module(key)
        frame(out,key,module.collect(),int(time.time()))
        if key=='field' and not old:
            try:
                for d in module.history():frame(out,key,d,int(time.time()),True)
            except Exception as e:print('history',type(e).__name__)
    except Exception as e:
        error=True
        print(key,'failed',type(e).__name__,flush=True)
    frames=[]
    for path in out.glob(key+'-*.json'):
        if not re.fullmatch(key+r'-[0-9]{10}\.json',path.name):continue
        stamp=int(path.stem.split('-')[1])
        if stamp<now-88200:path.unlink()
        elif stamp>=now-86400:frames.append(stamp)
    frames.sort()
    save(meta,dict(checked=now,frames=frames,error=error,limit=limit,interval=interval))
if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(lambda k:refresh(out,k),sys.argv[2:] or list(cfg)))

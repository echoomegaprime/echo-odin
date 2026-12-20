import requests,sys,json,time,math,datetime as dt,csv,io,concurrent.futures as cf,xml.etree.ElementTree as ET,email.utils
from pathlib import Path
sys.path.insert(0,'vendor')
root=Path('public/globe/data')
def get(url,**kw):
 r=requests.get(url,headers={'User-Agent':'OdinThor public dashboard (https://odinthor.echo-op.com/)'},timeout=14,**kw);r.raise_for_status();return r
def save(k,data):
 t=root/(k+'.tmp');t.write_text(json.dumps(dict(at=int(time.time()),data=data),allow_nan=False,separators=(',',':')));t.replace(root/(k+'.json'))
now=dt.datetime.now(dt.UTC).replace(minute=0,second=0,microsecond=0)
targets=[('comet',v) for v in ['1P','2P','67P','12P','29P','C/2023 A3','3I','C/2025 K1','C/2025 R3']]
try:
 d=get('https://ssd-api.jpl.nasa.gov/cad.api',params={'date-min':'now','date-max':'+30','dist-max':'0.2','fullname':'true'}).json()
 events=[dict(zip(d['fields'],row)) for row in d['data']]
 save('encounters',events)
 targets += [('flyby',v['des']) for v in sorted(events,key=lambda x:float(x['dist']))[:6]]
except Exception as e:print('cad',type(e).__name__)
out=[]
for kind,des in targets:
 try:
  cmd='DES='+des+';'+('CAP;NOFRAG;' if kind=='comet' else '')
  q=dict(format='json',COMMAND=cmd,CENTER='500@10',EPHEM_TYPE='VECTORS',VEC_TABLE='2',CSV_FORMAT='YES',OUT_UNITS='AU-D',TIME_TYPE='UT',START_TIME=now.strftime('%Y-%m-%d %H:%M'),STOP_TIME=(now+dt.timedelta(hours=26)).strftime('%Y-%m-%d %H:%M'),STEP_SIZE='15m')
  a=get('https://ssd.jpl.nasa.gov/api/horizons.api',params={k:v if k=="format" else "'"+v+"'" for k,v in q.items()}).json()['result']
  name=a.split('Target body name:')[1].splitlines()[0].split(' {')[0].strip()
  rows=[[float(z[i]) for i in [0,2,3,4]] for z in csv.reader(io.StringIO(a.split('$$SOE')[1].split('$$EOE')[0])) if z]
  assert len(rows)==105 and all(math.isfinite(x) for r in rows for x in r)
  print(des,name);out.append([name,kind+':'+des,rows])
 except Exception as e:print('skip',des,type(e).__name__)
 time.sleep(.35)
if out:save('minor',out)

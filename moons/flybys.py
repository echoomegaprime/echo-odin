import requests,csv,io,json,time,datetime as dt
from pathlib import Path
out={}
targets=[('901',-98,'2015-07-14','New Horizons'),('999',-98,'2015-07-14','New Horizons'),('801',-32,'1989-08-25','Voyager 2'),('705',-32,'1986-01-24','Voyager 2'),('502',-61,'2022-09-29','Juno'),('503',-61,'2021-06-07','Juno'),('501',-61,'2023-12-30','Juno'),('602',-82,'2015-10-28','Cassini'),('606',-82,'2017-04-22','Cassini'),('504',-77,'2001-05-25','Galileo'),('d486958',-98,'2019-01-01','New Horizons')]
for k,ship,day,n in targets:
 try:
  q=dict(COMMAND=ship,CENTER='500@'+(k if k.isdigit() else '486958;'),EPHEM_TYPE='VECTORS',VEC_TABLE='2',CSV_FORMAT='YES',OUT_UNITS='KM-S',TIME_TYPE='UT',START_TIME=day,STOP_TIME=str(dt.date.fromisoformat(day)+dt.timedelta(days=1)),STEP_SIZE='2m')
  z=requests.get('https://ssd.jpl.nasa.gov/api/horizons.api',params={'format':'json',**{t:"'"+str(v)+"'" for t,v in q.items()}},timeout=15).json()['result']
  rows=[[round(float(v[t]),2) for t in range(2,5)] for v in csv.reader(io.StringIO(z.split('$$SOE')[1].split('$$EOE')[0])) if v]
  j=min(range(len(rows)),key=lambda j:sum(x*x for x in rows[j]));print(k,n,j,round(sum(x*x for x in rows[j])**.5))
  if 0<j<len(rows)-1:out[k]=[n,day,j*2,rows[max(0,j-30):j+31]]
 except Exception as e:print(k,type(e).__name__)
 time.sleep(.4)
Path('flybys.json').write_text(json.dumps(out))

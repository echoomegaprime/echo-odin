import datetime as dt,requests,json,math,time,csv,io
from pathlib import Path
from collections import Counter
root=Path('../public/globe/data')
a=json.loads(Path('moons.json').read_text())
dwarfs={'999':'Pluto','1;':'Ceres','136199;':'Eris','136108;':'Haumea','136472;':'Makemake','2;':'Pallas','4;':'Vesta','10;':'Hygiea','50000;':'Quaoar','90377;':'Sedna','90482;':'Orcus','486958;':'Arrokoth','20000;':'Varuna','DES=1I;':'ʻOumuamua','DES=2I;':'Borisov','DES=3I;':'3I/ATLAS'}
lead='301 401 402 501 502 503 504 606 602 601 605 608 604 603 705 701 702 703 704 801 802 808 901 902 903 904 905'.split()
cent=dict(zip('Earth Mars Jupiter Saturn Uranus Neptune Pluto'.split(),[399,499,599,699,799,899,999]))
start=dt.datetime.now(dt.UTC).replace(minute=0,second=0,microsecond=0)
s=requests.Session()
for i,k in enumerate(lead+list(dwarfs)+sorted(set(a)-set(lead),key=lambda k:(len(k),k))):
 try:
  c=cent[a[k][0]] if k in a else 10
  step=60 if c==10 else min(180,max(5,int(float(a[k][12])*30)))
  q=dict(COMMAND=k,CENTER='500@'+str(c),EPHEM_TYPE='VECTORS',VEC_TABLE='2',CSV_FORMAT='YES',OUT_UNITS='KM-S',TIME_TYPE='UT',START_TIME=start.strftime('%Y-%m-%d %H:%M'),STOP_TIME=(start+dt.timedelta(hours=51)).strftime('%Y-%m-%d %H:%M'),STEP_SIZE=str(step)+'m')
  r=s.get('https://ssd.jpl.nasa.gov/api/horizons.api',params={'format':'json',**{t:"'"+v+"'" for t,v in q.items()}},timeout=12)
  if r.status_code==429:break
  z=r.json()['result']
  name=z.split('Target body name:')[1].splitlines()[0].split(' {')[0].strip()
  assert ('('+k+')' in name if k.isdigit() else (k.strip(';') in name if k[0].isdigit() else True)),name
  rows=[[round(float(v[t]),5) for t in range(2,8)] for v in csv.reader(io.StringIO(z.split('$$SOE')[1].split('$$EOE')[0])) if v]
  assert len(rows)>1
  f=root/('orbit-'+(k if k.isdigit() else 'd'+''.join(t for t in k if t.isdigit())+('i' if 'I' in k else ''))+'.json')
  tmp=f.with_suffix('.next')
  tmp.write_text(json.dumps(dict(name=name,start=start.timestamp(),step=step*60,rows=rows,center=c,facts=z.split('***\n')[1][:3800] if '***\n' in z else ''),allow_nan=False,separators=(',',':')))
  tmp.replace(f)
  if i<45:print(k,name,len(rows))
 except Exception as e:print('skip',k,str(e)[:85])
 time.sleep(.24)

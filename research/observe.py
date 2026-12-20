from replay import *
from PIL import Image
import re,io,concurrent.futures as cf
dest=Path('../public/globe/data')
now=int(time.time())
def get(u):
 r=requests.get(u,timeout=15);r.raise_for_status();return r
def image(u,k,b=None):
 if b is None:b=get(u).content
 im=Image.open(io.BytesIO(b));im.verify()
 f=dest/('obs-'+k+('.jpg' if im.format=='JPEG' else '.png'))
 tmp=f.with_suffix('.temp');tmp.write_bytes(b);tmp.replace(f);return f.name
def read(k):
 if k.startswith('P'):
  u='https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/NA/'+k+'.NA.tenv3'
  a={int(v[3]):v for v in [l.split() for l in get(u).text.splitlines()[1:]] if len(v)>=23 and v[0]==k}
  t=max(a);v=a[t];w=a[t-7]
  def coord(r,i):return float(r[i])+float(r[i+1])
  return dict(at=(t-40587)*86400,url=u,lat=float(v[-3]),lon=float(v[-2]),mm=[round(1000*(coord(v,i)-coord(w,i)),2) for i in [7,9,11]])
 if k=='radar':
  u='https://cmr.earthdata.nasa.gov/search/granules.json?short_name=OPERA_L3_DISP-S1_V1&point=-121.4,40.2&page_size=1&sort_key=-start_date'
  d=get(u).json()['feed']['entry'][0]
  src=next(v['href'] for v in d['links'] if v['href'].startswith('https://cumulus.asf.earthdatacloud.nasa.gov/BROWSE/') and v['href'].endswith('_BROWSE_low-res.png'))
  dates=re.findall(r'(\d{8})T',d['title'])
  def day(s):return dt.datetime.strptime(s,'%Y%m%d').replace(tzinfo=dt.UTC)
  return dict(url=src,file=image(src,k),start=day(dates[0]).date().isoformat(),at=int(day(dates[1]).timestamp()))
 if k=='cloud':
  u='https://cdn.star.nesdis.noaa.gov/GOES18/ABI/SECTOR/psw/13/'
  import email.utils
  src=u+'600x600.jpg';resp=get(src)
  return dict(url=src,file=image(src,k,resp.content),at=int(email.utils.parsedate_to_datetime(resp.headers['Last-Modified']).timestamp()))
 dart=k.startswith(('464','514'))
 u='https://www.ndbc.noaa.gov/data/realtime2/'+k+('.dart' if dart else '.txt')
 lines=get(u).text.splitlines();header=lines[0].split()
 vals={}
 for l in lines[2:]:
  try:
   row=l.split();t=int(dt.datetime(*map(int,row[:6 if dart else 5]),tzinfo=dt.UTC).timestamp())
   if t>now+60:continue
   if dart:
    value=float(row[7])
    if not 100<value<9000:continue
    vals[t]=[value,int(row[6])]
   else:
    p,s=[float(row[header.index(j)]) for j in ['PRES','WTMP']]
    if 850<p<1100 and -4<s<45:vals[t]=[p,s]
  except (ValueError,IndexError):pass
 t=max(vals);hist=sorted([x,v[0]] for x,v in vals.items() if t-x<=21600)
 return dict(url=u,at=t,value=vals[t],history=hist[-500:])
def job(k):
 try:
  v=read(k);print(k,iso(v['at']));return k,v
 except Exception as e:print(k,type(e).__name__,str(e)[:90]);return k,None
slow='slow' in sys.argv
keys=['P661','P268','P332','radar'] if slow else ['cloud','46404','46407','46411','51407','46042','46026','41010','42001']
with cf.ThreadPoolExecutor(4) as ex:records=dict(ex.map(job,keys))
print({k:v and iso(v['at']) for k,v in records.items()})
save(dest/('land.json' if slow else 'buoys.json'),dict(at=now,data=records))

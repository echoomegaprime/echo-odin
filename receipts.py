import os,json,time,gzip,hashlib,base64,sys,datetime as dt,email.utils,re,concurrent.futures as cf,xml.etree.ElementTree as ET
from pathlib import Path
import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
home=Path.home()/'odinthor'/'watch-records'
home.mkdir(mode=0o700,exist_ok=True)
keyfile=home/'receipt.key'
if not keyfile.exists():
 with os.fdopen(os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(Ed25519PrivateKey.generate().private_bytes_raw())
key=Ed25519PrivateKey.from_private_bytes(keyfile.read_bytes())
root=Path('public/globe/data')
def b64(b):return base64.b64encode(b).decode()
def dump(d):return json.dumps(d,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def atomic(p,b):
 t=p.with_suffix('.part');t.write_bytes(b);t.replace(p)
def archive(folder,name,b):
 directory=home/folder;directory.mkdir(exist_ok=True)
 path=directory/(name+'.gz')
 if not path.exists():atomic(path,gzip.compress(b,compresslevel=3,mtime=0))
def seal(k,record):
 body=dump(dict(feed=k,at=int(time.time()),**record))
 sig=key.sign(body);key.public_key().verify(sig,body)
 env=dump(dict(message=b64(body),signature=b64(sig)))
 archive('receipts',k+'-'+str(time.time_ns()),env)
 atomic(root/(k+'.signed'),env)
def ts(t):return int(dt.datetime.fromisoformat(t).timestamp())
def valid(t,limit):
 if not -90<=time.time()-t<=limit:raise ValueError('age')
def get(url,refs):
 r=requests.get(url,headers={'User-Agent':'OdinThor/2 (+https://odinthor.echo-op.com/)'},timeout=9)
 r.raise_for_status();raw=r.content
 if url.startswith('https://api.weather.gov/'):
  valid(email.utils.parsedate_to_datetime(r.headers['Date']).timestamp(),120)
  if int(r.headers.get('Age','0'))>120:raise ValueError('NWS cache stale')
 if len(raw)>10000000 or not raw:raise ValueError('size')
 digest=sha(raw);archive('sources',digest,raw);refs.append([url,digest])
 return raw
def txt(e,n):return (e.findtext('{*}'+n) or '').strip()
def nws(j):
 stamp=ts(j['updated']);valid(stamp,1800)
 if j.get('pagination',{}).get('next'):raise ValueError('partial')
 rows={};superseded=set()
 for f in j['features']:
  p=f['properties'];typ=p['messageType']
  if p['status']!='Actual' or p.get('scope','Public')!='Public' or 'test' in p['event'].lower():continue
  if typ in ('Update','Cancel'):superseded.update(x.get('identifier') for x in p.get('references') or [])
  if typ not in ('Alert','Update'):continue
  end=min(ts(p['expires']),ts(p.get('ends') or p['expires']))
  if end<=time.time() or ts(p['effective'])>time.time():continue
  rows[p['id']]=[p['event'],p['areaDesc'],p['severity'],end,p['sent'],f['id'],p.get('instruction')]
 return stamp,sorted([v for k,v in rows.items() if k not in superseded],key=lambda a:('Warning' not in a[0],a[2]!='Extreme',a[3]))
def atom(x):
 if x.tag!='{http://www.w3.org/2005/Atom}feed' or any(link.get('rel')=='next' for link in x.findall('{*}link')):raise ValueError('partial Atom')
 stamp=ts(txt(x,'updated'));valid(stamp,1800);rows=[]
 for e in x.findall('{*}entry'):
  if txt(e,'status')!='Actual' or txt(e,'msgType') not in ('Alert','Update') or 'test' in txt(e,'event').lower():continue
  end=ts(txt(e,'expires'))
  if end>time.time()>=ts(txt(e,'effective')):rows.append([txt(e,'event'),txt(e,'areaDesc'),txt(e,'severity'),end,txt(e,'sent'),txt(e,'id'),txt(e,'summary')])
 return stamp,rows
def parse(k,url,refs):
 raw=get(url,refs)
 if k=='nws':return nws(json.loads(raw))
 if k=='usgs':
  j=json.loads(raw);stamp=j['metadata']['generated']/1000;valid(stamp,240)
  if j['type']!='FeatureCollection' or len(j['features'])!=j['metadata']['count']:raise ValueError('partial')
  return stamp,[{'id':f['id'],'geometry':f['geometry'],'properties':{a:f['properties'][a] for a in ('mag','place','time')}} for f in j['features'] if f['properties']['type']=='earthquake']
 x=ET.fromstring(raw)
 if k in ('PAAQ','PHEB'):
  rows=[]
  for e in x.findall('{*}entry'):
   link=next(l.attrib['href'].strip() for l in e.findall('{*}link') if l.get('type')=='application/cap+xml')
   if not re.fullmatch('https://www[.]tsunami[.]gov/events/'+k+'/[A-Za-z0-9_/.-]+',link):raise ValueError('link')
   cap=ET.fromstring(get(link,refs));info=cap.find('{*}info')
   if txt(cap,'status')!='Actual' or txt(cap,'scope')!='Public' or info is None:continue
   rows.append([txt(x,'title'),txt(cap,'sent'),txt(e,'title'),ts(txt(info,'expires')),txt(cap,'msgType'),link,txt(info,'instruction')])
  if not rows:raise ValueError('no public bulletin')
  return ts(txt(x,'updated')),rows
 ch=x.find('channel');stamp=int(email.utils.parsedate_to_datetime(txt(ch,'pubDate')).timestamp());valid(stamp,3600)
 rows=[[txt(e,'title'),email.utils.parsedate_to_datetime(txt(e,'pubDate') or txt(ch,'pubDate')).isoformat(),''] for e in ch.findall('item') if txt(e,'title')]
 if not rows:raise ValueError('empty')
 return stamp,rows
sources={'nws':'https://api.weather.gov/alerts/active?status=actual','usgs':'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson','JTWC':'https://www.metoc.navy.mil/jtwc/rss/jtwc.rss',**{k:'https://www.tsunami.gov/events/xml/'+k+'Atom.xml' for k in ['PHEB','PAAQ']},**{k:'https://www.nhc.noaa.gov/index-'+k+'.xml' for k in ['at','ep','cp']}}
def run(k):
 refs=[];start=time.monotonic();alternate=False
 try:
  try:
   stamp,data=parse(k,sources[k],refs)
  except Exception as primary:
   if k=='nws':
    print('NWS primary unavailable, checking Atom',type(primary).__name__)
    alternate=True
    stamp,data=atom(ET.fromstring(get('https://api.weather.gov/alerts/active.atom',refs)))
   elif k=='usgs':
    raw=(home.parent/'data/earthquakes.geojson').read_bytes();j=json.loads(raw);stamp=j['metadata']['generated']/1000;valid(stamp,360);data=j['features'];archive('sources',sha(raw),raw);refs.append(['USGS site cache',sha(raw)])
   else:raise
  record=dict(ok=True,alternate=alternate,issued=stamp,data=data)
 except Exception as e:
  print(k,type(e).__name__);record=dict(ok=False,data=[],error='Source unavailable or delayed')
 record.update(sources=refs,latencyMs=round((time.monotonic()-start)*1000))
 seal(k,record)
 if record['ok'] and k!='usgs':atomic(root/(k+'.json'),dump(dict(at=int(time.time()),data=record['data'])))
if __name__=='__main__':
 with cf.ThreadPoolExecutor(8) as pool:list(pool.map(run,sources))

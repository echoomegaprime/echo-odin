import os,sys,json,time,base64,datetime,email.utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'site_runtime'))
from notice import ROOT,store,setup,clean,ORIGIN,endpoint
from py_vapid import Vapid
from pywebpush import webpush,WebPushException
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
import requests
class Direct(requests.Session):
 def request(self,*args,**kw):
  kw['allow_redirects']=False
  return super().request(*args,**kw)
def timestamp(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def alerts(point):
 r=requests.get('https://api.weather.gov/alerts/active?point='+point,headers={'User-Agent':'ODINTHOR/3 (https://odinthor.echo-op.com/)'},timeout=7,allow_redirects=False)
 now=time.time()
 if r.status_code!=200 or abs(now-email.utils.parsedate_to_datetime(r.headers['Date']).timestamp())>120 or int(r.headers.get('Age',0))>120:raise ValueError()
 d=r.json()
 if d.get('pagination',{}).get('next') or not -90<=now-timestamp(d['updated'])<=1800:raise ValueError()
 gone=set();events={}
 for f in d['features']:
  p=f['properties'];kind=p['messageType']
  if p['status']!='Actual' or p.get('scope','Public')!='Public':continue
  if kind in ('Cancel','Update'):gone.update(x.get('identifier') for x in p.get('references') or [])
  if kind not in ('Update','Alert') or p['severity'] not in ('Extreme','Severe') or any(k in p['event'].lower() for k in ['test','exercise']):continue
  end=min(timestamp(p['expires']),timestamp(p.get('ends') or p['expires']))
  if timestamp(p['effective'])<=now<end and timestamp(p['sent'])<=now+90:
   events[p['id']]=dict(kind='nws',event=p['event'][:120],id=p['id'],expires=int(end))
 return [v for k,v in events.items() if k not in gone]
def send(sub,msg):
 if not endpoint.fullmatch(sub['endpoint']):raise ValueError()
 with Direct() as session:
  res=webpush(subscription_info=sub,data=json.dumps(msg),vapid_private_key=str(ROOT/'vapid.pem'),vapid_claims={'sub':ORIGIN},timeout=7,ttl=max(0,min(90,int(msg['expires']-time.time()))),requests_session=session)
  if res.status_code not in (200,201,202):raise ValueError()
def main():
 os.umask(0o077);setup()
 key=ROOT/'vapid.pem'
 if not key.exists():
  v=Vapid();v.generate_keys()
  with key.open('xb') as f:f.write(v.private_pem())
 v=Vapid.from_file(str(key))
 pub=v.public_key.public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)
 encoded=base64.urlsafe_b64encode(pub).decode().rstrip('=')
 if not (ROOT/'public.txt').exists():(ROOT/'public.txt').write_text(encoded)
 if (ROOT/'public.txt').read_text()!=encoded:raise ValueError('key mismatch')
 with store() as db:
  clean(db,int(time.time()))
  devices=db.execute("select id,sub,point,challenge,status,expires from devices where status!='sent' order by abs(checked) limit 8").fetchall()
 errors=0
 for ident,raw,point,challenge,state,expires in devices:
  try:
   events=[dict(kind='verify',challenge=challenge,expires=expires)] if challenge else alerts(point)
   for msg in events:
    with store() as db:
     if not db.execute('select 1 from devices where id=? and expires>?',(ident,time.time())).fetchone():break
     if not challenge and db.execute('select 1 from sent where id=? and event=?',(ident,msg['id'])).fetchone():continue
    if msg['expires']<=time.time():continue
    send(json.loads(raw),msg)
    with store() as db:
     if challenge:db.execute("update devices set status='sent' where id=? and status='queued'",(ident,))
     else:db.execute('insert or ignore into sent values(?,?,?)',(ident,msg['id'],msg['expires']))
   with store() as db:db.execute("update devices set checked=?,status=case when status='delayed' then 'confirmed' else status end where id=?",(int(time.time()),ident))
  except Exception as e:
   errors+=1
   print("Provider failure",type(e).__name__,getattr(getattr(e,"response",None),"status_code",None))
   with store() as db:
    if isinstance(e,WebPushException) and getattr(e.response,'status_code',0) in (404,410):db.execute('delete from devices where id=?',(ident,))
    else:db.execute("update devices set checked=?,status=case when challenge is null then 'delayed' else status end where id=?",(-int(time.time()),ident))
 print('Checked',len(devices),'failures',errors)
if __name__=='__main__':main()

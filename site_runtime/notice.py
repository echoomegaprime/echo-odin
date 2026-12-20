"""Device capabilities, no directory or public listing. All state outside web root."""
import hashlib,json,os,re,secrets,sqlite3,time,threading
from pathlib import Path
from contextlib import contextmanager
ROOT=Path.home()/'odinthor'/'notice'
ORIGIN='https://odinthor.echo-op.com'
LIMIT=threading.BoundedSemaphore(8)
endpoint=re.compile(r'https://(?:(?:fcm\.googleapis\.com|jmt17\.google\.com)/fcm/send|updates\.push\.services\.mozilla\.com/wpush/v[12]|web\.push\.apple\.com)/[A-Za-z0-9_:.=-]{15,1024}')
def require(ok):
 if not ok:raise ValueError()
def digest(v):
 require(isinstance(v,str) and re.fullmatch('[A-Za-z0-9_-]{43}',v))
 return hashlib.sha256(v.encode()).hexdigest()
@contextmanager
def store():
 db=sqlite3.connect(ROOT/'devices.sqlite',timeout=3)
 try:
  with db:
   db.execute('pragma secure_delete=on')
   db.execute('begin immediate')
   yield db
 finally:db.close()
def setup():
 ROOT.mkdir(mode=0o700,exist_ok=True)
 with store() as db:
  db.execute('create table if not exists devices(id text primary key,url text unique,sub text,point text,expires integer,challenge text,status text,checked integer)')
  db.execute('create table if not exists solar_optin(id text primary key,since integer)')
  db.execute('create table if not exists sent(id text,event text,expires integer,primary key(id,event))')
  db.execute('create table if not exists family(room text,seat text,data text,expires integer,primary key(room,seat))')
  db.execute('create table if not exists throttle(k text primary key,t integer,n integer)')
def clean(db,now):
 for table in ['devices','sent','family']:db.execute('delete from '+table+' where expires<=?',(now,))
 db.execute('delete from solar_optin where id not in (select id from devices)')
 db.execute('delete from sent where id not in (select id from devices)')
 db.execute('delete from throttle where t<?',(now-3600,))
def action(d,source):
 op=d['op'];now=int(time.time())
 if op=='key':return dict(key=(ROOT/'public.txt').read_text())
 ident=digest(d['token'])
 with store() as db:
  clean(db,now)
  if op in ('join','share'):
   k=hashlib.sha256(source.encode()).hexdigest()
   db.execute('insert into throttle values(?,?,1) on conflict(k) do update set n=n+1',(k,now))
   require(db.execute('select n from throttle where k=?',(k,)).fetchone()[0]<=60)
  if op in ('share','read','leave'):
   seat=digest(d['seat'])
   if op=='leave':db.execute('delete from family where room=? and seat=?',(ident,seat))
   if op=='share':
    require(re.fullmatch('[A-Za-z0-9+/=]{40,1300}',d['data']))
    require(db.execute('select count(*) from family where room=? and seat!=?',(ident,seat)).fetchone()[0]<12)
    require(db.execute('select count(*) from family').fetchone()[0]<3000)
    db.execute('insert or replace into family values(?,?,?,?)',(ident,seat,d['data'],now+86400))
   return dict(rows=[r[0] for r in db.execute('select data from family where room=? order by expires desc',(ident,))])
  if op=='stop':
   db.execute('delete from solar_optin where id=?',(ident,))
   db.execute('delete from devices where id=?',(ident,));db.execute('delete from sent where id=?',(ident,));return dict(status='off')
  if op=='join':
   sub=d['sub'];point=d['point']
   require(endpoint.fullmatch(sub['endpoint']) and set(sub['keys'])=={'auth','p256dh'})
   for k,n in [('auth',22),('p256dh',87)]:require(re.fullmatch('[A-Za-z0-9_-]{'+str(n)+'}',sub['keys'][k]))
   require(re.fullmatch(r'-?\d{1,2}\.\d{4},-?\d{1,3}\.\d{4}',point))
   lat,lon=map(float,point.split(','));require(abs(lat)<=90 and abs(lon)<=180)
   require(db.execute('select count(*) from devices').fetchone()[0]<100)
   db.execute('insert into devices values(?,?,?,?,?,?,?,0)',(ident,sub['endpoint'],json.dumps(dict(endpoint=sub['endpoint'],keys=sub['keys'])),point,now+600,secrets.token_urlsafe(32),'queued'))
   if d.get('solar') is True:db.execute('insert into solar_optin values(?,?)',(ident,now))
  if op=='confirm':
   require(db.execute("update devices set expires=?,status='confirmed',challenge=null where id=? and challenge=? and status in ('queued','sent')",(now+30*86400,ident,d['challenge'])).rowcount==1)
  require(op in ('join','status','confirm'))
  row=db.execute('select status,expires,checked from devices where id=?',(ident,)).fetchone()
  return dict(status=row[0],expires=row[1],checked=row[2],solar=bool(db.execute('select 1 from solar_optin where id=?',(ident,)).fetchone())) if row else dict(status='off')
def dispatch(h):
 h.close_connection=True
 if not LIMIT.acquire(False):return h.send_error(503)
 try:
  h.connection.settimeout(5)
  require(h.command=='POST' and h.headers.get('Origin')==ORIGIN and h.headers.get_content_type()=='application/json')
  require(not h.headers.get('Transfer-Encoding') and len(h.headers.get_all('Content-Length') or [])==1)
  n=int(h.headers['Content-Length']);require(0<n<=4096)
  data=json.dumps(action(json.loads(h.rfile.read(n)),h.headers.get('CF-Connecting-IP',h.client_address[0]))).encode()
  code=200
 except Exception:
  data=b'{"error":"unavailable"}';code=400
 finally:LIMIT.release()
 h.send_response(code);h.send_header('Content-Type','application/json');h.send_header('Cache-Control','no-store');h.send_header('Content-Length',str(len(data)));h.end_headers();h.wfile.write(data)

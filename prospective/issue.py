from quality import validate
from catalog import *
import subprocess,sqlite3,os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
proto='ODIN-hour-v1'
def dbopen():
 db=sqlite3.connect(root/'forecast.sqlite',timeout=20)
 db.execute('CREATE TABLE IF NOT EXISTS ledger(kind text,start integer,body text,sig text,primary key(kind,start))')
 for op in ('update','delete'):
  db.execute(f"create trigger if not exists no_{op} before {op} on ledger begin select raise(abort,'append only'); end")
 return db
def key():
 path=root/'forecast.key'
 if not path.exists():
  with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:f.write(Ed25519PrivateKey.generate().private_bytes_raw())
 return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
def record(db,kind,start,d):
 validate(kind,start,d)
 raw=json.dumps(dict(protocol=proto,kind=kind,start=start,**d),sort_keys=True,separators=(',',':'),allow_nan=False)
 sig=key().sign(raw.encode()).hex()
 with db:db.execute('insert into ledger values(?,?,?,?)',(kind,start,raw,sig))
def rates(hist,z):
 hours=(hist['end']-hist['start'])//3600
 hits=set(int((q[1]-hist['start'])//3600) for q in hist['events'] if inside(q,z))
 active={h+i for h in hits for i in range(2,25) if h+i<hours}
 hits={h for h in hits if h>=24};active={h for h in active if h>=24}
 n=hours-24;p=(len(hits)+.5)/(n+1)
 return p,[(len(hits-b)+24*p)/(n-len(b)+24) for b in [active,set(range(24,hours))-active]]
def odds(p,m):return p*m/(1-p+p*m)
def issue():
 db=dbopen();now=int(time.time());start=(now//3600+1)*3600
 if not 300<=start-now<=1800 or db.execute("select 1 from ledger where kind='issue' and start=?",(start,)).fetchone():return
 data=(root/'training.json').read_bytes();hist=json.loads(data)
 assert hist['end']<=now
 first=db.execute("select body from ledger where kind='issue' order by start limit 1").fetchone()
 if first and json.loads(first[0])['training']!=hashlib.sha256(data).hexdigest():raise ValueError('training changed')
 prior=query(start-86400,start-3600)
 snap=json.loads((root.parent/'site/snapshot.json').read_text())
 sky=json.loads(subprocess.check_output(['node','sky.cjs',str(start+1800),json.dumps(zones)]))
 out=[]
 for z,a,r in zip(zones,sky,snap['zones'],strict=True):
  assert z==(r['name'],r['lat'],r['lon'])
  sat=r['saturation'];assert sat is not None and 0<=sat<=1
  p,c=rates(hist,z);recent=[q[0] for q in prior if inside(q,z)];b=c[bool(recent)]
  x=snap['sun']['goes_flux'];assert x is not None and x>0
  forecasts=dict(rate=p,cluster=b,odin=odds(b,2 if sat>=.8 else 1),solar=odds(b,2 if x>=1e-6 else 1),lunar=odds(b,2 if abs(a['tide'])>=.75 else 1),terminator=odds(b,2 if abs(a['sun'])<=3.44 else 1))
  out.append(dict(zone=z[0],sat=sat,flag=sat>=.8,sky=a,prior=recent,prob=forecasts))
 issued=int(time.time())
 if issued>start-300 or not 0<=issued-stamp(snap['updated_utc'])<=900:raise ValueError('late or stale')
 record(db,'issue',start,dict(issued=issued,source=snap['updated_utc'],training=hashlib.sha256(data).hexdigest(),goes=x,rows=out,zones=zones))
 print('Committed',iso(start),len(out))
if __name__=='__main__':issue()

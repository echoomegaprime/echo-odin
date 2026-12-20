from recheck import audit
from issue import *
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
pin='fd4b4054cb7f67e97819c0f4f1d40d440179c75a4ed0d7b18201d86d282d58d1'
pub=Ed25519PublicKey.from_public_bytes(bytes.fromhex(pin))
dest=Path('../public/globe/data')
def read(db):
 a={};b={}
 for kind,t,body,sig in db.execute('select * from ledger order by start'):
  pub.verify(bytes.fromhex(sig),body.encode());d=json.loads(body);validate(kind,t,d)
  assert d['protocol']==proto and d['start']==t and kind==d['kind'] and t%3600==0
  if kind=='issue':
   assert 300<=t-d['issued']<=1800 and d['zones']==list(map(list,zones)) and len(d['rows'])==5
   a[t]=d
  else:
   assert kind=='outcome' and d['checked']>=t+90000
   b[t]=d
  f=dest/f'forecast-{t}-{kind}.json'
  if not f.exists():save(f,dict(message=body,signature=sig))
 assert b.keys()<=a.keys()
 return a,b
def score(a,b):
 h=miss=false=quiet=events=matched=0;lead=[];bs={};paired=[]
 byzone={z[0]:dict(name=z[0],n=0,hit=0,miss=0,false=0,quiet=0) for z in zones}
 for t in sorted(b):
  for z,r in zip(zones,a[t]['rows'],strict=True):
   assert z[0]==r['zone']
   matches=[q for q in b[t]['events'] if q[4]>=5 and t<=q[1]<t+3600 and inside(q,z)]
   y=int(bool(matches));events+=len(matches)
   cell=byzone[z[0]]
   cell['n']+=1
   cell[('hit' if y else 'false') if r['flag'] else ('miss' if y else 'quiet')]+=1
   if r['flag']:
    h+=y;false+=1-y;matched+=len(matches)
    lead.extend((q[1]-a[t]['issued'])/60 for q in matches)
   else:miss+=y;quiet+=1-y
   for k,p in r['prob'].items():
    assert 0<=p<=1
    bs[k]=bs.get(k,0)+(y-p)**2
 n=h+miss+false+quiet
 return dict(byZone=list(byzone.values()),scored=n,hits=h,misses=miss,false=false,quiet=quiet,events=events,matched=matched,meanLeadMinutes=sum(lead)/len(lead) if lead else None,brier={k:v/n for k,v in bs.items()})
def judge():
 db=dbopen();now=int(time.time());a,b=read(db)
 for t in sorted(a.keys()-b.keys())[:24]:
  if now<t+90000:break
  try:
   ev=query(t,t+3600)
   validate('outcome',t,dict(checked=int(time.time()),events=ev))
  except Exception as e:
   print('outcome pending',t,type(e).__name__);continue
  record(db,'outcome',t,dict(checked=int(time.time()),events=ev))
 a,b=read(db)
 if not a:raise ValueError('no issues')
 latest=a[max(a)]
 result=dict(checked=int(time.time()),first=min(a),issued=5*len(a),pending=5*(len(a)-len(b)),gaps=max(0,(now+300-min(a))//3600+1-len(a)),latest=latest,overdue=5*sum(now>=t+90000 for t in a.keys()-b.keys()),late=5*sum(b[t]["checked"]>t+90300 for t in b),sourceAge=latest["issued"]-stamp(latest["source"]),audit=audit(dest,pub,b,now),protocol=proto,publicKey=pin,**score(a,b))
 save(dest/'forecast-index.json',dict(issues=sorted(a),outcomes=sorted(b),publicKey=pin))
 raw=json.dumps(result,separators=(',',':'),allow_nan=False)
 save(dest/'trial-signed.json',dict(message=raw,signature=key().sign(raw.encode()).hex()))
 save(dest/'prospective.json',result)
 print(result['issued'],result['scored'],result['pending'])
if __name__=='__main__':judge()

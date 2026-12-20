from replay import *
from scipy.stats import rankdata
from judge import pub,read,key,dest
import sqlite3,base64,itertools,collections
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
now=int(time.time())
def stream(k):
 env=json.loads((dest/(k+'.signed')).read_bytes())
 msg=base64.b64decode(env['message'])
 verify=Ed25519PrivateKey.from_private_bytes((root.parent/'watch-records/receipt.key').read_bytes()).public_key()
 verify.verify(base64.b64decode(env['signature']),msg)
 d=json.loads(msg)
 if d['feed']!=k or not d['ok'] or not 0<=now-d['at']<160:raise ValueError('stale')
 return d['data']
def monitor(db):
 signals={}
 for k in ['usgs','nws','PAAQ','PHEB']:
  try:
   a=stream(k)
   if k=='usgs':v=len({q['id'] for q in a if q['properties']['mag']>=5 and now-3600<=q['properties']['time']/1000<now})
   elif k=='nws':v=len({q[5] for q in a if q[3]>now and q[0].endswith('Warning')})
   else:v=len({q[5] for q in a if q[3]>now and q[4]!='Cancel' and any(x in q[0].lower() for x in ['warning','watch','advisory'])})
   signals[k]=v
  except Exception as e:print(k,type(e).__name__)
 if 'PAAQ' in signals and 'PHEB' in signals:signals['tsunami']=signals.pop('PAAQ')+signals.pop('PHEB')
 hour=now//3600*3600
 if now-hour<600 or not db.execute('select 1 from pairs').fetchone():
  with db:
   for k,v in signals.items():db.execute('insert or ignore into pairs values(?,?,?,?)',(hour,k,v,now))
 pairs=[]
 for k,j in itertools.combinations(['usgs','nws','tsunami'],2):
  a=db.execute('select a.v,b.v from pairs a join pairs b on a.h=b.h where a.k=? and b.k=? and abs(a.t-b.t)<180 and a.h>=?',(k,j,now-90*86400)).fetchall()
  r=None
  if len(a)>=720 and all(np.std(x)>0 for x in zip(*a)):r=round(float(np.corrcoef(np.array(a).T)[0,1]),4)
  pairs.append([k,j,len(a),r])
 return pairs
def shadow(db):
 start=(now//3600+1)*3600
 if 300<=start-now<=1800 and not db.execute('select 1 from shadow where t=?',(start,)).fetchone():
  rows=query(start-7*86400,start-3600)
  hist=json.loads((dest/'replay.json').read_text())
  out=[]
  for z,r in zip(zones,hist['rows'],strict=True):
   assert z[0]==r['name']
   latest=max((q[1] for q in rows if inside(q,z)),default=None)
   age=(start-latest)/3600 if latest else 1e10
   out.append(dict(zone=z[0],last=latest,p=float(risk(age,r['params'])),base=float(risk(1e10,r['params']))))
  at=int(time.time());body=json.dumps(dict(model='decay-1',start=start,issued=at,rows=out),sort_keys=True)
  if start-at>=300:
   with db:db.execute('insert into shadow values(?,?,?)',(start,body,key().sign(body.encode()).hex()))
 out={}
 for t,body,sig in db.execute('select * from shadow order by t'):
  pub.verify(bytes.fromhex(sig),body.encode());d=json.loads(body);assert d['start']==t and t-d['issued']>=300
  for z,r in zip(zones,d['rows'],strict=True):
   if z[0]!=r['zone'] or not all(type(r[k]) in (int,float) and 0<=r[k]<=1 for k in ('p','base')):raise ValueError('invalid comparison')
  out[t]=d['rows']
  f=dest/f'decay-{t}.json'
  if not f.exists():save(f,dict(message=body,signature=sig))
 return out
def metrics(rows):
 if not rows:return {}
 rows=sorted(rows,key=lambda r:r[:2])
 prev=None;names={z[0] for z in zones}
 for t,n,y0,flag,p in rows:
  if prev==(t,n) or t%3600 or n not in names or y0 not in (0,1) or type(flag)!=bool:raise ValueError('invalid zone-hour')
  if not p or p.keys()!=rows[0][4].keys() or not all(type(v) in (int,float) and 0<=v<=1 for v in p.values()):raise ValueError('invalid model')
  prev=t,n
 y=np.array([r[2] for r in rows]);models={}
 for k in rows[0][4]:
  v=np.array([r[4][k] for r in rows])
  bins=[]
  for lo,hi in zip([0,.001,.005,.02,.1],[.001,.005,.02,.1,1.01]):
   keep=(v>=lo)&(v<hi)
   if keep.any():bins.append([int(keep.sum()),float(v[keep].mean()),float(y[keep].mean())])
  costs=[]
  for c in [.001,.01,.05]:
   cost=float(np.where(v>=c,c,y).mean())
   costs.append(round(float(min(c,y.mean())-cost),8))
  pos=int(y.sum());neg=len(y)-pos
  auc=float((rankdata(v)[y==1].sum()-pos*(pos+1)/2)/(pos*neg)) if pos and neg else None
  models[k]=dict(auc=auc,brier=float(np.mean((v-y)**2)),bins=bins,cost=costs)
 clusters=[]
 for z in zones:
  prev=0;run=longest=count=0
  for t,n,y0,flag,_ in rows:
   if n==z[0] and not y0 and flag:
    count+=1;run=run+1 if t-prev==3600 else 1;prev=t;longest=max(longest,run)
  clusters.append([z[0],count,longest])
 byhour=collections.defaultdict(set)
 for t,n,actual,flag,_ in rows:
  if flag and not actual:byhour[t].add(n)
 common=collections.Counter(pair for names in byhour.values() for pair in itertools.combinations(sorted(names),2))
 return dict(n=len(rows),events=int(y.sum()),models=models,clusters=clusters,shared=[[a,b,c] for (a,b),c in common.most_common()])
def main():
 db=sqlite3.connect(root/'experiments.sqlite')
 db.execute('create table if not exists pairs(h integer,k text,v integer,t integer,primary key(h,k))')
 db.execute('create table if not exists shadow(t integer primary key,body text,sig text)')
 pairs=monitor(db);s=shadow(db)
 a,b=read(sqlite3.connect('file:'+str(root/'forecast.sqlite')+'?mode=ro',uri=True))
 rows=[];matched=[];active=[];quiet=[];late=0
 for t in sorted(b):
  if b[t]['checked']>t+90000+300:late+=1;continue
  for i,z in enumerate(zones):
   y=int(any(q[4]>=5 and t<=q[1]<t+3600 and inside(q,z) for q in b[t]['events']))
   r=a[t]['rows'][i];v=(t,z[0],y,r['flag'],r['prob']);rows.append(v)
   if t in s:
    w=(*v[:-1],dict(v[-1],decay=s[t][i]['p']))
    matched.append(w)
    (active if s[t][i]['last'] else quiet).append(w)
 result=dict(at=now,signals=s[max(s)] if s else [],start=max(s) if s else None,pairs=pairs,trial=metrics(rows),contest=metrics(matched),active=metrics(active),quiet=metrics(quiet),late=late)
 raw=json.dumps(result,allow_nan=False,separators=(',',':'))
 save(dest/'lab-summary.json',dict(message=raw,signature=key().sign(raw.encode()).hex()))
 save(dest/'research.json',result);print('paired',len(matched),'late hours',late)
if __name__=='__main__':main()

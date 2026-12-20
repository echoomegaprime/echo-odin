from quality import validate
from catalog import zones,inside,query,save,time,json
from issue import key
def changes(before,after):
 return [z[0] for z in zones if any(inside(q,z) for q in before)!=any(inside(q,z) for q in after)]
def audit(dest,pub,b,now):
 due=[t for t in sorted(b) if now>=t+608400 and b[t]['checked']<t+608400]
 n=changed=tries=0
 for t in due:
  f=dest/f'forecast-{t}-revision.json'
  if not f.exists():
   if tries>=1:continue
   tries+=1
   try:
    events=query(t,t+3600)
    d=dict(start=t,checked=int(time.time()),events=events,kind='revision')
    validate('outcome',t,d)
   except Exception as e:
    print('revision pending',t,type(e).__name__);continue
   raw=json.dumps(d,separators=(',',':'),allow_nan=False)
   save(f,dict(message=raw,signature=key().sign(raw.encode()).hex()))
  env=json.loads(f.read_text());pub.verify(bytes.fromhex(env['signature']),env['message'].encode())
  d=json.loads(env['message']);validate('outcome',t,d)
  if d['start']!=t or d['kind']!='revision' or d['checked']<t+608400:raise ValueError('revision')
  n+=1;changed+=len(changes(b[t]['events'],d['events']))
 return dict(rechecked=n*5,revised=changed,outstanding=(len(due)-n)*5)

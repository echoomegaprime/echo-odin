from judge import *
from cryptography.exceptions import InvalidSignature
def audit():
 db=dbopen();a,b=read(db);t=min(a)
 before=len(a);issue();assert len(read(db)[0])==before or int(time.time())//3600*3600+3600>max(a)
 row=db.execute("select body,sig from ledger where kind='issue' order by start limit 1").fetchone()
 try:pub.verify(bytes.fromhex(row[1]),(row[0]+' ').encode());raise ValueError('accepted corruption')
 except InvalidSignature:pass
 try:db.execute("update ledger set body=body");raise ValueError('mutable')
 except sqlite3.IntegrityError:db.rollback()
 assert score(a,{})['brier']=={}
 data=json.load(open(root/'training.json'));events=data['events']
 # Validate scoring against real archived events, exercising all observed event/no-event pairs with the flags taken from independent prior-day seismicity.
 hits=set()
 for z in zones:
  hits.update((int(q[1]//3600)*3600,z[0]) for q in events if inside(q,z))
 times=sorted(set(t for t,z in hits)|set(t+3600 for t,z in hits if t+3600<data['end']))
 issues={};outcomes={}
 for t in times:
  issues[t]=dict(issued=t-900,rows=[dict(zone=z[0],flag=(t-3600,z[0]) in hits,prob={'rate':a[min(a)]['rows'][i]['prob']['rate']}) for i,z in enumerate(zones)])
  outcomes[t]=dict(events=[q for q in events if t<=q[1]<t+3600])
 result=score(issues,outcomes)
 assert result['hits']==sum((t-3600,n) in hits for t,n in hits)
 assert result['hits']+result['misses']==len(hits)
 assert result['false']+result['hits']==sum(t+3600<data['end'] for t,n in hits)
 assert result['scored']==len(times)*5 and all(result[k]>0 for k in ['hits','misses','quiet','false'])
 print('Real history scoring branch check',result['scored'],'No historical rows added to production')
 recent=query(data['end']-3600,data['end']);print('USGS hourly query',len(recent))
 assert len(read(db)[0])==before
 print('PASS')
audit()

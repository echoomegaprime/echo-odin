"""ODINTHOR direct private SMS and independently opted-in solar Web Push."""
import datetime,fcntl,hashlib,ipaddress,json,os,re,sqlite3,subprocess,sys,time
from pathlib import Path
import requests
from sms import events,utc
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'protect'))
from worker import send,setup,store
PRIVATE=Path.home()/'odinthor/grid-private'
FEED=ROOT/'public/globe/data/solar-events.json'

def candidates(data,now):
    for key,ts,body in events(data,now):
        start=int(utc(ts).timestamp())
        until=start+dict(flare=3600,estimate=7200,alert=1800)[key.split(':')[0]]
        if key.startswith('estimate:'):
            until=min(until,int(utc(key[9:]).timestamp()))
        if until>now.timestamp():
            yield key,start,until,body

def capture(db,data,now):
    db.execute('create table if not exists queue(event text,slot int,started int,expires int,body text,state text,mid text unique,primary key(event,slot))')
    with db:
        for key,start,end,body in candidates(data,now):
            for slot in range(2):
                mid=hashlib.sha256(('odin-v1/'+str(slot)+'/'+key).encode()).hexdigest()[:21]
                db.execute("insert or ignore into queue values(?,?,?,?,?,'pending',?)",(key,slot,start,end,body,mid))
        db.execute("update queue set state='expired' where state='pending' and expires<=?",(now.timestamp(),))
        db.execute('delete from queue where expires<?',(now.timestamp()-86400*30,))

def private(name):
    p=PRIVATE/name
    if p.is_symlink() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise ValueError()
    return json.loads(p.read_text())

def gateway():
    cfg=private('pixel.json')
    if cfg.get('enabled') is not True:return
    targets=private('recipients.json')
    if len(targets)!=2 or len(set(targets))!=2 or not all(re.fullmatch(r'\+1\d{10}',n) for n in targets):raise ValueError()
    peers=json.loads(subprocess.check_output(['tailscale','status','--json'],timeout=5))['Peer']
    peer=next(v for v in peers.values() if v['ID']==cfg['peer'] and v['OS']=='android' and v['Online'])
    ip=ipaddress.ip_address(peer['TailscaleIPs'][0])
    if ip not in ipaddress.ip_network('100.64.0.0/10'):raise ValueError()
    route=json.loads(subprocess.check_output(['ip','-j','route','get',str(ip)],timeout=3))
    if route[0]['dev']!='tailscale0':raise ValueError()
    session=requests.Session()
    session.trust_env=False
    session.auth=(cfg['user'],cfg['password'])
    return session,'http://'+str(ip)+':8080/messages',targets,int(cfg['since'])

def deliver(db):
    if not (PRIVATE/'pixel.json').exists():return 'unconfigured'
    g=gateway()
    if not g:return 'disabled'
    session,url,targets,since=g
    with session:
        rows=db.execute("""select slot,expires,body,state,mid from queue where started>=?
          and ((state='pending' and expires>?) or (state in ('checking','accepted','sent') and expires>?))
          order by state='pending' desc,started desc limit 8""",(since,time.time(),time.time()-86400)).fetchall()
        for slot,end,body,state,mid in rows:
            r=session.get(url+'/'+mid,allow_redirects=False,timeout=4)
            if r.status_code==404 and state=='pending':
                ttl=int(end-time.time())
                if ttl<10:continue
                with db:
                    if not db.execute("update queue set state='checking' where mid=? and state='pending'",(mid,)).rowcount:continue
                try:
                    r=session.post(url,json=dict(id=mid,phoneNumbers=[targets[slot]],textMessage=dict(text='ODINTHOR '+body),ttl=ttl,withDeliveryReport=True),allow_redirects=False,timeout=6)
                except requests.ConnectTimeout:
                    with db:db.execute("update queue set state='pending' where mid=?",(mid,))
                    raise
                if r.status_code==409:continue
            if r.status_code==404 and state!='pending':continue
            if r.status_code not in (200,201,202):return 'gateway error '+str(r.status_code)
            ack=r.json()
            if ack.get('id')!=mid:raise ValueError()
            s=str(ack.get('state','')).lower()
            result=s if s in ('sent','delivered','failed') else 'accepted'
            with db:db.execute('update queue set state=? where mid=?',(result,mid))
    return 'configured'

def push(db):
    setup()
    with store() as users:
        rows=users.execute("""select d.id,d.sub,o.since from devices d join solar_optin o on d.id=o.id
         where d.challenge is null and d.status in ('confirmed','delayed') and d.expires>?""",(time.time(),)).fetchall()
    count=0
    for ident,sub,since in rows:
        for key,end,body in db.execute('select event,expires,body from queue where slot=0 and started>=? and expires>?',(since,time.time())):
            tag='solar:'+key
            with store() as users:
                if not users.execute('select 1 from solar_optin join devices using(id) where id=? and expires>?',(ident,time.time())).fetchone():break
                if users.execute('select 1 from sent where id=? and event=?',(ident,tag)).fetchone():continue
            try:send(json.loads(sub),dict(kind='solar',event=body,id=tag,expires=end))
            except Exception:
                print('Solar push unavailable')
                continue
            with store() as users:users.execute('insert or ignore into sent values(?,?,?)',(ident,tag,end))
            count+=1
    print('Solar push subscriptions',len(rows),'accepted',count)

def main():
    os.umask(0o077)
    with (PRIVATE/'dispatch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=sqlite3.connect(PRIVATE/'delivery.sqlite')
        capture(db,json.loads(FEED.read_text()),datetime.datetime.now(datetime.timezone.utc))
        try:print('SMS',deliver(db))
        except Exception as ex:print('SMS unavailable',type(ex).__name__)
        print('Outbox',db.execute('select state,count(*) from queue group by state').fetchall())
        push(db)
if __name__=='__main__':main()

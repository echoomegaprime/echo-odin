"""Private outbox, with opt-in Twilio delivery. Never replay an old alert."""
import os,json,re,sys,sqlite3,base64,urllib.parse,urllib.request
from datetime import datetime,timezone
from pathlib import Path
from solar import utc

def events(d,now):
    if not 0 <= (now-utc(d['updated_utc'])).total_seconds() <= 600:return
    def fresh(k):
        return d['sources'][k]['status'] in ('ok','cached')
    for f in d['flares']:
        if not fresh('latest' if f.get('latest_only') else 'flares'):continue
        if not 0 <= (now-utc(f['begin_utc'])).total_seconds() <= 3600:continue
        if not re.fullmatch(r'[ABCMX]\d+(?:\.\d+)?',f.get('flare_class') or ''):continue
        yield ('flare:'+f['begin_utc'],f['begin_utc'],'GOES flare '+f['flare_class']+' reported. Onset '+f['begin_utc']+'. No CME implied.')
    for a in d['arrivals']:
        if fresh('donki') and 0 <= (now-utc(a['issued_utc'])).total_seconds() <= 7200 and utc(a['time_utc'])>now:
            yield ('estimate:'+a['time_utc'],a['issued_utc'],'NASA model Earth shock ETA '+a['time_utc']+'. Estimate only.')
    for a in d['alerts']:
        if fresh('alerts') and 0 <= (now-utc(a['time_utc'])).total_seconds() <= 1800:
            yield ('alert:'+a['id'],a['time_utc'],'NOAA '+a['title'][:65]+' '+a['time_utc'])

def send(number,message):
    sid=os.environ['TWILIO_ACCOUNT_SID']
    if not re.fullmatch('AC[a-fA-F0-9]{32}',sid):raise ValueError()
    token=base64.b64encode((sid+':'+os.environ['TWILIO_AUTH_TOKEN']).encode()).decode()
    body=urllib.parse.urlencode({'From':os.environ['TWILIO_FROM_PHONE'],'To':number,'Body':message}).encode()
    req=urllib.request.Request('https://api.twilio.com/2010-04-01/Accounts/'+sid+'/Messages.json',data=body,headers={'Authorization':'Basic '+token})
    class LocalOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a): return None
    with urllib.request.build_opener(LocalOnly).open(req,timeout=12) as response:
        return response.status==201 and json.load(response).get('status') in ('queued','sent','accepted','sending','delivered')

def process(d,db,now,enabled=False,targets=()):
    db.execute('create table if not exists notices(event text,slot integer,status text,primary key(event,slot))')
    db.execute('create table if not exists logs(at text primary key,source text)')
    db.execute('insert or ignore into logs values(?,?)',(d['updated_utc'],json.dumps({k:d[k] for k in ['goes','latest','sources']})))
    db.commit()
    for key,ts,body in events(d,now):
        for i in range(2):
            db.execute("insert or ignore into notices values(?,?,'pending')",(key,i))
            db.commit()
            if not enabled:continue
            with db:
                if not db.execute("update notices set status='attempting' where event=? and slot=? and status='pending'",(key,i)).rowcount:continue
            try:
                status='accepted' if send(targets[i],'ODINTHOR '+body+' https://odinthor.echo-op.com/globe/#solar-events') else 'rejected'
            except Exception:
                status='unconfirmed'
            with db:db.execute('update notices set status=? where event=? and slot=?',(status,key,i))
    return db.execute('select status,count(*) from notices group by status').fetchall()

if __name__=='__main__':
    os.umask(0o077)
    here=Path.home()/'odinthor'/'grid-private'
    here.mkdir(exist_ok=True,mode=0o700)
    enable=os.getenv('ODIN_SMS_ENABLED')=='1'
    targets=[]
    if enable:
        dest=here/'recipients.json'
        if dest.stat().st_mode & 0o077:sys.exit('Unsafe permissions')
        targets=json.loads(dest.read_text())
        if len(set(targets))!=2 or len(targets)!=2 or not all(re.fullmatch(r'\+1\d{10}',n) for n in targets):sys.exit('Invalid destinations')
        if not all(os.getenv(k) for k in ['TWILIO_ACCOUNT_SID','TWILIO_AUTH_TOKEN','TWILIO_FROM_PHONE']):sys.exit('Missing sender binding')
    print('SMS enabled' if enable else 'No delivery',process(json.loads(Path(sys.argv[1]).read_text()),sqlite3.connect(here/'events.db'),datetime.now(timezone.utc),enable,targets))

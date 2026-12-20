"""Jason Bell public auto-IMF comparison. No warning distribution."""
import json,time,sys,hashlib,fcntl,requests
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'prospective'))
from catalog import iso,stamp,zones,inside,save
from quality import validate,finite
DATA=ROOT/'public/globe/data'
STATE=Path.home()/'odinthor/challenger'
URL='https://themostunlikely.github.io/gods-eye-view/data/odin.json'
KEY=Ed25519PublicKey.from_public_bytes(bytes.fromhex('fd4b4054cb7f67e97819c0f4f1d40d440179c75a4ed0d7b18201d86d282d58d1'))
PROTOCOL='ODIN-Bell-paired-v1'

def signed(t,k):
    e=json.loads((DATA/f'forecast-{t}-{k}.json').read_text())
    raw=e['message'].encode()
    KEY.verify(bytes.fromhex(e['signature']),raw)
    d=json.loads(raw)
    validate(k,t,d)
    if d['kind']!=k or d['protocol']!='ODIN-hour-v1' or d['start']!=t:
        raise ValueError('trial mismatch')
    return d,hashlib.sha256(raw).hexdigest()

def select(d,t,now):
    live=d['live']
    if not 0<=now-stamp(live['updated_utc'])<=3600:
        raise ValueError('stale feed')
    return match(d['auto_imf']['entries'],t,now)

def match(entries,t,now):
    import datetime
    parse=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(datetime.timezone.utc).timestamp()
    if not isinstance(entries,list):raise ValueError('feed')
    flags=set()
    for e in entries:
        if e['kind']!='auto-imf' or e['status']!='prediction' or e['magnitude_floor']!=5:continue
        if not stamp(e['logged_at_utc'])<=now:raise ValueError('future entry')
        if not (parse(e['window_start_utc'])<=t and t+3600<=parse(e['window_end_utc'])):continue
        for f in e['flagged']:
            x,y=f['lon'],f['lat']
            if not(finite(x) and finite(y) and abs(x)<=180 and abs(y)<=90):raise ValueError('geometry')
            flags.update(z[0] for z in zones if inside((None,None,x,y,5),z))
    return sorted(flags)

def freeze(t):
    a,digest=signed(t,'issue')
    r=requests.get(URL,timeout=10)
    r.raise_for_status()
    d=r.json()
    now=int(time.time())
    if not (a['issued']<=now<=t-300):raise ValueError('late')
    flags=select(d,t,now)
    # Freeze all inputs before grading. A public flag doubles odds once.
    obj=dict(protocol=PROTOCOL,t=t,issued=now,flags=flags,digest=digest,
             live={k:v for k,v in d['live'].items() if k!='wind_series'},
             ground=d.get('ground'),entries=d['auto_imf']['entries'])
    path=STATE/f'{t}.json'
    if path.exists():raise FileExistsError
    save(path,obj)

def models(a,flags):
    for z,r in zip(zones,a['rows'],strict=True):
        j=z[0] in flags
        b,o=r['prob']['cluster'],r['prob']['odin']
        boost=lambda p:2*p/(1+p) if j else p
        yield z,dict(baseline=(b,False),original=(o,r['flag']),
                     experimental=(boost(b),j),combined=(boost(o),r['flag'] or j))

def metrics(items):
    n=len(items)
    hits=sum(f and y for p,f,y,l in items)
    alarms=sum(f for p,f,y,l in items)
    positives=sum(y for p,f,y,l in items)
    return dict(n=n,hits=hits,misses=positives-hits,false=alarms-hits,
                quiet=n-alarms-positives+hits,
                brier=sum((p-y)**2 for p,f,y,l in items)/n if n else None,
                mean_lead_minutes=sum(l for p,f,y,l in items if f and y)/hits if hits else None,
                calibration=dict(predicted=sum(p for p,f,y,l in items)/n,observed=positives/n) if n else None)

def diagnostics(x):
    live=x['live']
    d,s=live.get('density'),live.get('speed_kms')
    g=x.get('ground') or {}
    e,c=g.get('telluric_mV_per_km'),g.get('conductivity_S_per_m')
    if not live.get('wind_active') or not 0<=x['issued']-stamp(live['density_observed_utc'].rstrip('Z')+'Z')<=3600:
        return {}
    lag=1450/d if finite(d) and d>0 else None
    a=e/100*(c/.01) if finite(e) and finite(c) and e>=0 and c>0 else None
    return dict(density_lag_min=lag,absorption=a,adjusted_min=lag/(1+a) if lag and a is not None else None,
                transit_min=25000/s if finite(s) and s>0 else None,observed=live['density_observed_utc'])

def report(now,status):
    data={k:[] for k in ['baseline','original','experimental','combined']}
    issued=scored=overdue=active=0
    latest=None
    for path in sorted(STATE.glob('[0-9]*.json')):
        t=int(path.stem)
        x=json.loads(path.read_text())
        a,digest=signed(t,'issue')
        if not(x['protocol']==PROTOCOL and x['t']==t and x['digest']==digest and
               a['issued']<=x['issued']<=min(now,t-300) and
               select(dict(live=x['live'],auto_imf=dict(entries=x['entries'])),t,x['issued'])==x['flags']):
            raise ValueError('invalid freeze')
        issued+=1
        latest=dict(start=iso(t),issued=iso(x['issued']),flags=x['flags'],feed=x['live']['updated_utc'],
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),diagnostics=diagnostics(x),
                    forecasts={z[0]:m for z,m in models(a,x['flags'])})
        if now<t+90000:continue
        try:
            o,_=signed(t,'outcome')
        except FileNotFoundError:
            overdue+=1
            continue
        if o['checked']>now:raise ValueError('future check')
        scored+=1
        active+=len(x['flags'])
        for z,m in models(a,x['flags']):
            events=[q[1] for q in o['events'] if inside(q,z)]
            lead=(min(events)-x['issued'])/60 if events else None
            for k,(p,f) in m.items():
                data[k].append((p,f,bool(events),lead))
    start=int((STATE/'start').read_text())
    skipped=max(0,(now+299)//3600-start//3600+1-issued+int(bool(latest and stamp(latest['start'])>now+299)))
    stats={k:metrics(v) for k,v in data.items()}
    rows=[dict(test='Paired trial · Jason Bell',result=f'{issued} frozen hours · {scored} graded · {skipped} skipped',
               limits=f'{status} · {overdue} overdue. Five 300 km zones, M5+ USGS. Grade after 25 h. Research only.'),
          dict(test='Public auto-IMF',result=f'{active} graded zone flags',
               limits='Each flag doubles odds by design. No public flag means unchanged odds. Density lag is diagnostic only.')]
    for k,v in stats.items():
        b=v['brier']
        detail='No mature observations'
        if b is not None:
            c=v['calibration']
            lead=v['mean_lead_minutes']
            detail=f"Predicted {c['predicted']:.4%}, observed {c['observed']:.4%}"
            if lead is not None:detail+=f" · mean hit lead {lead:.1f} min"
        rows.append(dict(test=k.capitalize(),result='Awaiting outcomes' if b is None else f"Brier {b:.8f} · {v['n']} zone-hours",
                    limits=f"{v['hits']} hits · {v['misses']} misses · {v['false']} false flags. {detail}."))
    return dict(updated_utc=iso(now),protocol=PROTOCOL,issued=issued,pending=issued-scored,scored=scored,
                skipped=skipped,rows=rows,models=stats,latest=latest,source=URL)

def main(out):
    STATE.mkdir(exist_ok=True,parents=True)
    with (STATE/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        now=int(time.time())
        t=(now//3600+1)*3600
        if not (STATE/'start').exists():
            first=min([int(p.stem) for p in STATE.glob('[0-9]*.json')]+[t if t-now>=300 else t+3600])
            (STATE/'start').write_text(str(first))
        status='Between issue windows'
        if (STATE/f'{t}.json').exists():status='Hour frozen'
        elif 300<=t-now<=1800:
            try:
                freeze(t)
                status='Hour frozen'
            except Exception as err:
                status='Issue unavailable · '+type(err).__name__
                print(status,file=sys.stderr)
        save(out,report(int(time.time()),status))

if __name__=='__main__':
    main(Path(sys.argv[1]))

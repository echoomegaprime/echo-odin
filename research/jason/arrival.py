"""Replay the one published auto-IMF candidate, without changing official scores.
Run with python3 arrival.py [path/to/event.json]. Requires requests.
USGS provisional records may change. Missing intervals are never filled.
"""
import sys, math, json, statistics, requests, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

here = Path(__file__).resolve().parent
source = Path(sys.argv[1]) if len(sys.argv) > 1 else here/'event.json'
events = json.loads(source.read_text())['auto_imf']['entries']
event, = [e for e in events if e['prediction_hash'] == 'd9bff5ddc1e49e06']
def utc(key):
    return datetime.fromisoformat(event[key].replace('Z', '+00:00'))
def stamp(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ')
def get(base, params):
    for i in range(2):
        try:
            r = requests.get(base, params=params, timeout=9)
            r.raise_for_status()
            return r.json()
        except (ValueError, requests.RequestException):
            if i: raise
            time.sleep(1)
start, stop = utc('window_start_utc'), utc('window_end_utc')
arrival = utc('arrival_utc')
assert start == arrival and stop-start == timedelta(days=1) and event['magnitude_floor'] == 5
t = (arrival-utc('spike_time_utc')).total_seconds()
lead = (arrival-utc('logged_at_utc')).total_seconds()
assert 0 < lead < t
distance = t*event['speed_km_s']
assert abs(distance - 1500000) < 1
rows = []
def add(test,result,limits):
    rows.append(dict(test=test,result=result,limits=limits))
add('17 Dec 2026 · auto-IMF timing', f'1,500,000 km ÷ {event["speed_km_s"]} km/s = {t/60:.2f} min. Expected {arrival:%H:%M:%S} UTC. Logged {lead/60:.2f} min before that.',
    'Reproduces one estimate. Source log time does not establish prior public issuance or an observed impact.')
# 20 successive 1-minute differences ending at 03:54 through 04:13 UTC.
minute = arrival.replace(second=0, microsecond=0)
def geomag(pair):
    station, day = pair
    mid = minute-timedelta(days=day)
    lo, hi = mid-timedelta(minutes=10), mid+timedelta(minutes=10)
    try:
        data = get('https://geomag.usgs.gov/ws/data/',dict(id=station,starttime=stamp(lo),
            endtime=stamp(hi),elements='H',sampling_period=60,format='json'))
        v, = data['values']
        if v['id'] != 'H' or v['metadata']['station'] != station: return None
        if data['times'] != [stamp(lo+timedelta(minutes=k)).replace('Z','.000Z') for k in range(21)]: return None
        h = v['values']
        if len(h)!=21 or not all(x is not None and math.isfinite(x) and 0<x<90000 for x in h): return None
        return max(abs(b-a) for a,b in zip(h,h[1:]))
    except (ValueError, KeyError, requests.RequestException): return None
stations = ['GUA','HON','BOU']
keys = [(s,d) for s in stations for d in range(8)]
with ThreadPoolExecutor(max_workers=4) as pool:
    results = dict(zip(keys,pool.map(geomag,keys)))
for s in stations:
    actual = results[s,0]
    controls = [results[s,d] for d in range(1,8) if results[s,d] is not None]
    print(s,actual,controls,flush=True)
    if actual is None or len(controls)<4:
        add('USGS H · '+s,'Insufficient observations','Requires 21 consecutive minute values per window and ≥4 complete prior days.')
        continue
    add('USGS H · '+s, f'Peak absolute change {actual:.3f} nT/min vs prior median {statistics.median(controls):.3f}. {sum(c>=actual for c in controls)}/{len(controls)} controls equaled or exceeded it.',
        '03:53–04:13 UTC vs same window on preceding 7 days. Ground field variation alone cannot confirm arrival or causation.')
def km(a,b):
    x,y = map(math.radians,(a['lat'],b[1]))
    dl = math.radians(a['lon']-b[0])
    return 12742*math.asin(min(1, math.sqrt(math.sin((y-x)/2)**2 + math.cos(x)*math.cos(y)*math.sin(dl/2)**2)))
catalog = get('https://earthquake.usgs.gov/fdsnws/event/1/query', dict(format='geojson',
    starttime=stamp(start),endtime=stamp(stop+timedelta(seconds=1)),minmagnitude=5,eventtype='earthquake'))
features = catalog['features']
assert len(features)==catalog['metadata']['count']<20000
quakes = [q for q in features if start.timestamp() <= q['properties']['time']/1000 < stop.timestamp()]
print([q['id'] for q in quakes])
nearest = []
if quakes:
    for zone in event['flagged']:
        dist = min(km(zone,q['geometry']['coordinates']) for q in quakes)
        nearest.append(f'{zone["zone"]} {dist:,.0f} km')
add('USGS M5+ · 24 h from estimated arrival', f'{len(quakes)} worldwide.' + (' Nearest epicenters to flagged points: '+', '.join(nearest)+'.' if nearest else ''),
    'One candidate. No predefined hit radius in this record. No hit, miss or forecast skill assigned.')
out = here/'arrival.json'
tmp = out.with_suffix('.tmp')
tmp.write_text(json.dumps(dict(rows=rows), ensure_ascii=False, indent=2)+'\n')
tmp.replace(out)

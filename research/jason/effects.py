"""Compare consecutive complete UTC bins bracketing GOES peaks. Descriptive only.
python3 -B effects.py /path/to/effects.json
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile
import json, math, requests, sys, time, re

BIN = 10800
DAY = 86400
SWPC = 'https://services.swpc.noaa.gov/'
SOURCES = {
    'flares': SWPC+'json/goes/primary/xray-flares-7-day.json',
    'kp': SWPC+'products/noaa-planetary-k-index.json',
    'dst': SWPC+'products/kyoto-dst.json',
    'quakes': 'https://earthquake.usgs.gov/fdsnws/event/1/query',
}

def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def epoch(text):
    d = datetime.fromisoformat(text.replace('Z', '+00:00'))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()

def number(x):
    return type(x) in (float,int) and math.isfinite(x)

def collect(now):
    # Allow 30 minutes after each complete bin for catalog ingestion.
    stop = ((now-1800)//BIN)*BIN
    start = stop-8*DAY
    params = dict(format='geojson', starttime=stamp(start), endtime=stamp(stop),
                  minmagnitude=5, eventtype='earthquake', orderby='time-asc')
    def fetch(k):
        try:
            r = requests.get(SOURCES[k],params=params if k=='quakes' else None,timeout=12)
            r.raise_for_status()
            data = r.json()
            if k != 'quakes' and not isinstance(data,list):
                raise ValueError(k)
            return data
        except (ValueError, requests.RequestException):
            if k in ('kp','dst'):
                return []
            raise
    with ThreadPoolExecutor(max_workers=4) as pool:
        raw = dict(zip(SOURCES,pool.map(fetch,SOURCES)))
    cat = raw['quakes']
    features = cat['features']
    if (cat['metadata']['generated']/1000 < stop or len(features) >= 20000
            or len(features) != cat['metadata']['count']
            or len({f['id'] for f in features}) != len(features)):
        raise ValueError('Incomplete or duplicated USGS catalog')
    quakes = []
    for f in features:
        p = f['properties']
        if p['mag'] < 5 or p['type'] != 'earthquake':
            raise ValueError('Unexpected USGS record')
        quakes.append(p['time']/1000)
    kp = {epoch(r['time_tag']):r['Kp'] for r in raw['kp']
          if number(r.get('Kp')) and 0<=r['Kp']<=9 and (r.get('station_count') or 0)>0}
    dst = {epoch(r['time_tag']):r['dst'] for r in raw['dst']
           if number(r.get('dst')) and abs(r['dst'])<2000}
    def measures(t,prefix):
        hours = [dst.get(t+i*3600) for i in range(3)]
        return {prefix+'_quakes':sum(t<=q<t+BIN for q in quakes),
                prefix+'_kp':kp.get(t),prefix+'_utc':stamp(t),
                prefix+'_dst':round(mean(hours),2) if None not in hours else None}
    # Keep strongest completed flare per bin and greedily take earliest
    # non-overlapping triples. Exclude the peak bin from both groups.
    bins = {}
    for r in raw['flares']:
        flux = r.get('max_xrlong')
        if (not number(flux) or flux<=0 or not r.get('max_time') or not r.get('end_time')
                or not re.fullmatch(r'[ABCMX]\d+(?:\.\d+)?',r.get('max_class') or '')):
            continue
        peak = epoch(r['max_time'])
        b = int(peak//BIN)*BIN
        if (b-BIN<start or b+2*BIN>stop or peak<now-7*DAY
                or not epoch(r['begin_time'])<=peak<=epoch(r['end_time'])<=now):
            continue
        if b not in bins or bins[b][0]<flux:
            bins[b] = (flux,peak,r['max_class'])
    events = []
    next_start = start
    for b,(_,peak,label) in sorted(bins.items()):
        if b-BIN < next_start:
            continue
        events.append(dict(peak_utc=stamp(peak), flare=label,
            **measures(b-BIN,'pre'), **measures(b+BIN,'post')))
        next_start = b+2*BIN
    rows = []
    def row(test,result,limits):
        rows.append(dict(test=test,result=result,limits=limits))
    n = len(events)
    row('GOES X-ray peaks · trailing 7 days',
        f'{n} non-overlapping time blocks from {len(bins)} eligible peak bins. USGS cutoff {stamp(stop)}.',
        'Strongest completed flare per 3 h UTC bin. Earliest non-overlapping blocks. Compare adjacent 3 h bins, excluding the peak bin. Other flares can occur in either bin.')
    if n:
        before = sum(e['pre_quakes'] for e in events)
        after = sum(e['post_quakes'] for e in events)
        row('USGS M5+ worldwide',f'{before} before vs {after} after across {n} pairs ({3*n} h per side).',
            'Provisional counts. No causal link, forecast skill or local ground response inferred.')
    for metric,title,unit in [('kp','NOAA planetary Kp',''),('dst','Kyoto Dst via NOAA',' nT')]:
        pairs = [(e['pre_'+metric],e['post_'+metric]) for e in events
                 if e['pre_'+metric] is not None and e['post_'+metric] is not None]
        result = 'No complete pairs.'
        if pairs:
            a,b = map(mean,zip(*pairs))
            result = f'Mean {a:.2f}{unit} before vs {b:.2f}{unit} after ({len(pairs)}/{n} pairs).'
        row(title,result,'Missing bins excluded. Global indices, not direct local measurements. Flare peak time is not plasma arrival time.')
    return dict(updated_utc=stamp(now),sources=SOURCES,rows=rows,events=events[::-1])

if __name__ == '__main__':
    output = Path(sys.argv[1])
    payload = json.dumps(collect(int(time.time())),allow_nan=False,ensure_ascii=False)
    with NamedTemporaryFile(mode='w',dir=output.parent,delete=False,encoding='utf-8') as f:
        f.write(payload+'\n')
    temp = Path(f.name)
    temp.chmod(0o444)
    temp.replace(output)

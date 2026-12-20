"""Read-only NOAA GOES, SWPC and NASA DONKI snapshot. python3 solar.py OUTPUT_PATH"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.parse
import urllib.request

SWPC = 'https://services.swpc.noaa.gov/'
GOES = SWPC+'json/goes/primary/'
URLS = {'goes': GOES+'xrays-6-hour.json', 'flares': GOES+'xray-flares-7-day.json',
        'latest': GOES+'xray-flares-latest.json','alerts': SWPC+'products/alerts.json',
        'donki': 'https://api.nasa.gov/DONKI/WSAEnlilSimulations'}
TTL = {'flares': 600, 'donki':3600}
MAX_AGE = {'goes':600,'latest':600,'alerts':900,'flares':3600,'donki':10800}

def utc(value):
    d = datetime.fromisoformat(value.replace('Z','+00:00'))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)

def iso(d):
    return d.isoformat(timespec='seconds').replace('+00:00','Z')

def stamp(value):
    return iso(utc(value))

def flux_class(x):
    if isinstance(x,(int,float)) and math.isfinite(x) and x>0:
        for letter,threshold in zip('XMCBA',(1e-4,1e-5,1e-6,1e-7,1e-8)):
            if x>=threshold or letter=='A':
                return f'{letter}{math.floor(x/threshold*10+1e-12)/10:.1f}'
    return None

def flare(row):
    start=stamp(row['begin_time'])
    peak=row.get('max_time')
    end=row.get('end_time')
    x=row.get('max_xrlong')
    label=row.get('max_class')
    if not isinstance(label,str) or not re.fullmatch(r'[ABCMX]\d+(?:\.\d+)?', label):
        label=flux_class(x)
    return dict(begin_utc=start,end_utc=stamp(end) if end and end!='Unk' else None,
                time_utc=stamp(peak) if peak and peak!='Unk' else start,
                flux=x if flux_class(x) else None,flare_class=label,active=False)

def normalize(key,rows):
    if not isinstance(rows,list):
        raise ValueError(key)
    if key=='goes':
        valid=[r for r in rows if r.get('energy')=='0.1-0.8nm' and flux_class(r.get('flux'))]
        r=max(valid,key=lambda a:utc(a['time_tag']))
        return dict(time_utc=stamp(r['time_tag']),flux=r['flux'],flare_class=flux_class(r['flux']),
                    satellite=r.get('satellite'),contamination=r.get('electron_contaminaton'))
    if key=='latest':
        r=max(rows,key=lambda a:utc(a['time_tag']))
        result=flare(r)
        result['report_utc']=stamp(r['time_tag'])
        result['open_report']=('end_time' in r and r['end_time'] is None)
        return result
    if key=='flares':
        return [flare(r) for r in rows]
    out=[]
    if key=='alerts':
        for r in rows:
            msg=r['message']
            title=next((s.strip() for s in msg.splitlines()
                        if re.match(r'^(?:CONTINUED )?ALERT:.*(?:geomagnetic|sudden impulse|K-index)',s.strip(),re.I)),None)
            if title:
                out.append(dict(time_utc=stamp(r['issue_datetime']),title=title,message=msg[:5000],
                                id=r['product_id']+'-'+stamp(r['issue_datetime'])))
    elif key=='donki':
        for r in rows:
            if not r.get('estimatedShockArrivalTime'):
                continue
            link=r.get('link') or ''
            out.append(dict(time_utc=stamp(r['estimatedShockArrivalTime']),issued_utc=stamp(r['modelCompletionTime']),
                            id=r['simulationID'],minor=r.get('isEarthMinorImpact'),glancing=r.get('isEarthGB'),
                            inputs=[dict(start_utc=stamp(x['cmeStartTime']),id=x.get('CMEID'),speed=x.get('speed'))
                                    for x in (r.get('cmeInputs') or []) if x.get('cmeStartTime')],
                            link=link if link.startswith('https://ccmc.gsfc.nasa.gov/DONKI/') else None))
    return sorted(out,key=lambda r:r['time_utc'],reverse=True)

def fetch(key,now,old):
    previous=old.get('sources',{}).get(key,{})
    data=old.get({'donki':'arrivals'}.get(key,key))
    if key=='flares' and data:
        data=[row for row in data if not row.get('latest_only')]
    when=previous.get('fetched_utc')
    if when and utc(when)>now:
        when=None
        data=None
    if key=='donki' and data and 'inputs' not in data[0]:
        when=None
    status='cached'
    if not when or (now-utc(when)).total_seconds()>=TTL.get(key,0):
        url=URLS[key]
        if key=='donki':
            url+='?'+urllib.parse.urlencode({'startDate':(now-timedelta(days=12)).date(),
                 'endDate':now.date(),'api_key':os.getenv('NASA_API_KEY') or 'DEMO_KEY'})
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
            with urllib.request.urlopen(req, timeout=10) as response:
                data=normalize(key,json.loads(response.read(8_000_000)))
            when=iso(now)
            status='ok'
        except Exception:
            status='stale' if when else 'unavailable'
    age=int((now-utc(when)).total_seconds()) if when else None
    measured=data.get('time_utc' if key=='goes' else 'report_utc') if key in ('goes','latest') and data else None
    if measured:
        age=int((now-utc(measured)).total_seconds())
    if age is not None and (age>MAX_AGE[key] or age < -60):
        status='stale'
    meta=dict(url=URLS[key],status=status,fetched_utc=when,age_seconds=age)
    if measured:
        meta['observed_utc']=measured
    if age is None or age>MAX_AGE[key] or age < -60:
        data=None
    return key,meta,data

def collect(old):
    now=datetime.now(timezone.utc)
    d={'updated_utc':iso(now),'sources':{}}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for key,meta,data in pool.map(lambda key:fetch(key,now,old),URLS):
            d['sources'][key]=meta
            d['arrivals' if key=='donki' else key]=data if data is not None or key in ('goes','latest') else []
    events={r['begin_utc']:{**r,'active':False} for r in d['flares']}
    last=d['latest']
    if last:
        start=last['begin_utc']
        prior=events.get(start)
        if not prior or last['end_utc'] or not prior['end_utc']:
            last['active']=bool(last['open_report'] and d['sources']['latest']['status']=='ok'
                                and start<=last['report_utc'])
            events[start]={**last,'latest_only':not prior}
    d['flares']=sorted(events.values(),key=lambda r:r['begin_utc'],reverse=True)
    return d

def publish(path):
    old=json.loads(path.read_text()) if path.exists() else {}
    data=collect(old)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w') as stream:
        tmp=Path(stream.name)
        try:
            json.dump(data,stream,allow_nan=False,separators=(',',':'))
            stream.flush()
            os.fsync(stream.fileno())
            tmp.chmod(0o644)
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)
    return data

if __name__=='__main__':
    result=publish(Path(sys.argv[1]))
    print({key:meta['status'] for key,meta in result['sources'].items()})

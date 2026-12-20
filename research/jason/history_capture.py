"""Collect historical public inputs. Run in research/jason after research/history.py."""
import json, re, gzip, requests, pathlib, hashlib, datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
snapshot=json.loads(Path('event.json').read_text())
base='https://services.swpc.noaa.gov/'
field=base+'json/lists/rgeojson/InterMagEarthScope/'
def get(url):
    r=requests.get(url,timeout=25)
    r.raise_for_status()
    return r
files=re.findall(r'href="([0-9]{8}T[0-9]{6}-[a-z0-9.\-]+\.json)"',get(field).text,re.I)
entry=snapshot['auto_imf']['entries'][0]
urls={
    'wind':base+'products/geospace/propagated-solar-wind.json',
    'flares':base+'json/goes/primary/xray-flares-7-day.json',
    'events':'https://earthquake.usgs.gov/fdsnws/event/1/query?'+urlencode(dict(
        format='geojson',starttime=entry['window_start_utc'],endtime=entry['window_end_utc'],
        minmagnitude=entry['magnitude_floor'],eventtype='earthquake')),
    **{'field'+str(i):field+files[-i] for i in [10,70,130]}
}
with ThreadPoolExecutor(4) as pool:
    data=dict(zip(urls,[r.json() for r in pool.map(get,urls.values())]))
print(len(data['events']['features']), data['wind'][1], data['wind'][-1])
data['quakes']=[]
for yr in range(2000,2026,5):
    data['quakes']+=json.loads((Path.home()/'odinthor/prospect/archive'/str(yr)).read_text())
data['auto']=entry
data['shock']=snapshot['effects_ledger'][0]['inputs']
data['urls']=urls
data['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
print(len(data['quakes']),urls)
Path('history-input.json.gz').write_bytes(gzip.compress(json.dumps(data,separators=(',',':'),allow_nan=False).encode(),mtime=0))

"""Named commercial AIS positions, Fintraffic / digitraffic.fi (CC BY 4.0).
https://www.digitraffic.fi/en/terms-of-service/
Filtered, joined, deduplicated and reformatted. Not for navigation.
"""
from datetime import datetime, timezone
import requests
from math import isfinite
import time


SOURCE = 'https://www.digitraffic.fi/en/marine-traffic/'
LICENSE = 'https://creativecommons.org/licenses/by/4.0/'
BASE = 'https://meri.digitraffic.fi/api/ais/v1/'
HEADERS = {'Accept': '*/*', 'Digitraffic-User': 'ODINTHOR/1.0 https://odinthor.echo-op.com',
           'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'}
TTL = 900

def _fetch(path):
    response = requests.get(BASE + path, headers=HEADERS, timeout=10)
    response.raise_for_status()
    return response.json()

def _num(x):
    return type(x) in (float, int) and isfinite(x)

def _rows(meta, features, now):
    ships = {}
    for item in meta:
        code = item.get('shipType')
        name = item.get('name')
        if not isinstance(name, str) or type(code) is not int:
            continue
        name = ' '.join(name.replace('@', ' ').split())[:32]
        category = ('Tug' if code == 52 else
                    {6: 'Passenger', 7: 'Cargo', 8: 'Tanker'}.get(code // 10))
        if category and name and not set('<>&').intersection(name):
            ships[item['mmsi']] = (name, category)
    latest = {}
    for feature in features:
        p = feature.get('properties') or {}
        vessel = p.get('mmsi')
        ts = p.get('timestampExternal')
        geom = feature.get('geometry') or {}
        xy = geom.get('coordinates')
        if vessel not in ships or not _num(ts) or not (now-TTL <= ts/1000 <= now):
            continue
        if geom.get('type') != 'Point' or not isinstance(xy, list) or len(xy) < 2:
            continue
        lon, lat = xy[:2]
        if not (_num(lat) and _num(lon) and 53 <= lat <= 67 and 9 <= lon <= 33):
            continue
        if vessel in latest and latest[vessel][0] >= ts:
            continue
        name, category = ships[vessel]
        detail = ['AIS', category]
        sog, cog = p.get('sog'), p.get('cog')
        if _num(sog) and 0 <= sog < 102.2:
            detail.append(f'{sog:.1f} kn')
        if _num(cog) and 0 <= cog < 360:
            detail.append(f'course {cog:.1f}°')
        latest[vessel] = (ts, [lat, lon, name, ' · '.join(detail), int(ts/1000), LICENSE])
    return [row for _, row in sorted(latest.values(), key=lambda x:-x[0])[:5000]]

def collect():
    meta = _fetch('vessels')
    data = _fetch('locations?from=' + str(int((time.time()-TTL)*1000)))
    now = time.time()
    rows = _rows(meta, data['features'], now)
    if not rows:
        raise ValueError('No fresh named commercial Baltic AIS reports')
    return {'source':'Fintraffic / digitraffic.fi', 'url':SOURCE,
            'coverage':'Baltic region · commercial AIS within 15 min · filtered and joined · CC BY 4.0 · not for navigation',
            'rows':rows}

if __name__ == '__main__':
    snapshot = collect()
    rows = snapshot['rows']
    now = time.time()
    assert 0 < len(rows) <= 5000
    assert all(53 <= lat <= 67 and 9 <= lon <= 33 and name and now-901 <= ts <= now and link==LICENSE
               for lat,lon,name,detail,ts,link in rows)
    assert all(a[4] >= b[4] for a,b in zip(rows, rows[1:]))
    print(len(rows), 'ships, newest observation', datetime.fromtimestamp(rows[0][4],timezone.utc))

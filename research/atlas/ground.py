"""Recent station observations and BGS chart links. No inferred electric field."""
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USGS = 'https://geomag.usgs.gov/ws/data/'
ION = 'https://prop.kc2g.com/api/stations.json'
BGS = 'https://geomag.bgs.ac.uk/data_service/space_weather/geoelectric/'
CODES = 'BOU BSL BRW CMO DED FRD GUA HON NEW SHU SIT SJG TUC'.split()
CHARTS = [('esk', 'Eskdalemuir', 55.314, -3.206),
          ('ler', 'Lerwick', 60.138, -1.184),
          ('had', 'Hartland', 50.995, -4.484)]


def _fetch(url, chart=False):
    req = Request(url, headers={'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    with urlopen(req, timeout=9) as response:
        if chart:
            if response.read(8) != b'\x89PNG\r\n\x1a\n':
                raise ValueError('Expected PNG')
            return int(parsedate_to_datetime(response.headers['Last-Modified']).timestamp())
        return json.loads(response.read(2_000_000))


def _epoch(stamp):
    dt = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    return int((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _mag(code, now):
    utc = lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(s))
    url = USGS + '?' + urlencode(dict(id=code, elements='H,Z', sampling_period=60,
                                     format='json', starttime=utc(now-1320), endtime=utc(now)))
    data = _fetch(url)
    station = data['metadata']['intermagnet']['imo']
    if station['iaga_code'] != code:
        return []
    lon, lat = station['coordinates'][:2]
    components = {v['id']: v['values'] for v in data['values']}
    for i in reversed(range(len(data['times']))):
        t = _epoch(data['times'][i])
        h, z = [components[k][i] for k in 'HZ']
        if not 0 <= now-t <= 1200 or not all(_number(v) and abs(v) < 99999 for v in (h,z)):
            continue
        detail = f'USGS magnetic field · H {h:.1f} · Z {z:.1f} nT'
        if i and t-_epoch(data['times'][i-1]) == 60:
            prev = components['H'][i-1]
            if _number(prev) and abs(prev) < 99999:
                detail += f' · ΔH {h-prev:+.1f} nT/min'
        return [[lat, (lon+180)%360-180, f"{station['name']} · {code}", detail, t, url]]
    return []


def _ions(now):
    rows = []
    for item in _fetch(ION):
        try:
            station = item['station']
            t = _epoch(item['time'])
            f = item['fof2']
            if not 0 <= now-t <= 1800 or not _number(f) or not 0 < f < 100:
                continue
            lat, lon = float(station['latitude']), float(station['longitude'])
            if not (-90 <= lat <= 90 and -180 <= lon <= 360):
                continue
            detail = f"KC2G ionosonde · F2 critical frequency {f:.2f} MHz"
            height = item.get('hmf2')
            if _number(height) and 0 < height < 1000:
                detail += f' · hmF2 {height:.1f} km'
            rows.append([lat, (lon+180)%360-180, f"{station['name']} · {station['code']}", detail, t, ION])
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
            continue
    return rows


def _chart(entry, now):
    code, name, lat, lon = entry
    url = BGS + code + '_6hr_py.png'
    t = _fetch(url, chart=True)
    if not 0 <= now-t <= 1800:
        return []
    return [[lat, lon, name + ' · BGS chart', 'Open six-hour measured geoelectric field chart. '
             'Time is chart update only. Check the plot for sensor gaps.', t, url]]


def collect():
    now = int(time.time()//60)*60
    groups = [[], [], []]
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [(1, pool.submit(_ions, now))]
        jobs.extend((2, pool.submit(_chart, x, now)) for x in CHARTS)
        jobs.extend((0, pool.submit(_mag, code, now)) for code in CODES)
        for index, job in jobs:
            try:
                groups[index].extend(job.result())
            except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, OverflowError):
                continue
    mag, ions, plots = groups
    return dict(source='USGS · KC2G · British Geological Survey', url='https://geomag.usgs.gov/ws/docs',
                coverage=f'{len(mag)}/{len(CODES)} magnetometers ≤20 min · {len(ions)} ionosondes ≤30 min · '
                         f'{len(plots)}/3 BGS chart updates ≤30 min. Missing stations omitted. Research only.',
                rows=mag + ions + plots)

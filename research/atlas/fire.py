"""NASA LANCE FIRMS near-real-time VIIRS C2 and MODIS C6.1 thermal anomalies.

https://firms.modaps.eosdis.nasa.gov/content/active_fire/
Display the returned attribution, coverage and disclaimer link with the data.
Each position is one observed pixel centre, not a perimeter or ignition.
"""
import csv
import io
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import lru_cache
from urllib.request import Request, urlopen

BASE = 'https://firms.modaps.eosdis.nasa.gov/data/active_fire/'
FILES = {
    'N20': 'noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv',
    'N21': 'noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_24h.csv',
    'MODIS': 'modis-c6.1/csv/MODIS_C6_1_Global_24h.csv',
}
MAX_ROWS = 25000


@lru_cache(maxsize=16)
def midnight(day):
    return (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400


def read(args):
    product, now = args
    request = Request(BASE + FILES[product], headers={'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    try:
        with urlopen(request, timeout=14) as response:
            raw = response.read(48_000_001)
    except OSError:
        return []
    if len(raw) > 48_000_000:
        return []
    records = []
    try:
        for r in csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding='utf-8-sig')):
            try:
                hour, minute = divmod(int(r['acq_time']), 100)
                if not (0 <= hour <= 23 and 0 <= minute < 60):
                    continue
                at = midnight(r['acq_date']) + hour*3600 + minute*60
                if not now - 86400 < at <= now:
                    continue
                lat, lon = float(r['latitude']), float(r['longitude'])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    continue
                sat, confidence = r['satellite'], r['confidence']
                if product == 'MODIS':
                    sat = {'A':'Aqua','T':'Terra'}[sat]
                    if not 0 <= int(confidence) <= 100:
                        continue
                    confidence += '%'
                elif sat != product or confidence not in ('high','nominal','low'):
                    continue
                power = float(r['frp'])
                if not math.isfinite(power) or power < 0:
                    continue
                records.append((at, power, lat, lon, sat, confidence))
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
    except (csv.Error, UnicodeError):
        return []
    return records


def collect():
    now = int(time.time())
    with ThreadPoolExecutor(max_workers=3) as pool:
        feeds = dict(zip(FILES, pool.map(read, [(key, now) for key in FILES])))
    data = [r for feed in feeds.values() for r in feed]
    if not data or max(r[0] for r in data) < now - 6*3600:
        raise RuntimeError('NASA FIRMS unavailable or no recent global detections')
    if len(data) > MAX_ROWS:
        # Keep a real observation, never interpolate or average reported positions.
        for scale in (100, 50, 20, 10, 5, 2, 1, .5, .25):
            cells = {}
            for rec in data:
                key = math.floor(rec[2]*scale), math.floor(rec[3]*scale)
                if key not in cells or rec > cells[key]:
                    cells[key] = rec
            if len(cells) <= MAX_ROWS:
                break
        visible = list(cells.values())
        mode = f'Latest pixel per {1/scale:g}° cell of {len(data):,}'
    else:
        visible = data
        mode = 'All available pixels'
    rows = [[lat, lon, f'{sat} hotspot', f'FRP {power:g} MW · confidence {conf}', at]
            for at, power, lat, lon, sat, conf in sorted(visible, reverse=True)]
    missing = [key for key, feed in feeds.items() if not feed]
    note = ' · Missing '+', '.join(missing) if missing else ''
    delayed = [key for key, feed in feeds.items() if feed and max(row[0] for row in feed) < now-21600]
    if delayed:
        note += ' · Over 6 h old '+', '.join(delayed)
    return dict(source='NASA LANCE FIRMS · VIIRS / MODIS · disclaimer',
                url='https://firms.modaps.eosdis.nasa.gov/download/Readme.pdf#page=3',
                coverage='Global · 24 h · '+mode+note+'. Thermal anomalies may include non-fire heat sources. No evacuation guidance.',
                rows=rows)

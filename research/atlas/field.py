"""US NOAA SWPC 3-D empirical EMTF model. One-minute product, no interpolation here."""
import json
import math
import re
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen

ROOT = 'https://services.swpc.noaa.gov/json/lists/rgeojson/InterMagEarthScope/'
PRODUCT = 'https://www.spaceweather.gov/products/geoelectric-field-1-minute-empirical-emtf-3d-model'
FILES = re.compile(r'href="((\d{8}T\d{6})-\d+-Efield-empirical-EMTF-[0-9.]+-0\.5x0\.5\.json)"')
RHO = 50.0  # assumed uniform resistivity (ohm metres), not a measurement


def _get(url):
    req = Request(url, headers={'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    with urlopen(req, timeout=9) as response:
        return response.read(4_000_000)


def _index():
    found = {}
    now = time.time()
    for name, utc in FILES.findall(_get(ROOT).decode()):
        stamp = int(datetime.strptime(utc, '%Y%m%dT%H%M%S').replace(tzinfo=timezone.utc).timestamp())
        if stamp <= now:
            found[stamp] = name
    if not found:
        raise ValueError('EMTF index unavailable')
    return found


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _frame(stamp, name):
    data = json.loads(_get(ROOT + name))
    if data.get('product_version') != 'InterMagEarthScope' or data.get('type') != 'FeatureCollection':
        raise ValueError('Unexpected NOAA EMTF format')
    rows = []
    seen = set()
    for cell in data['features']:
        if cell['geometry']['type'] != 'Point':
            continue
        lon, lat = cell['geometry']['coordinates']
        prop = cell['properties']
        x, y, q = (prop.get(k) for k in ('Ex', 'Ey', 'quality_flag'))
        if not all(map(_finite, (lat, lon, x, y, q))) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        if (lat, lon) in seen:
            raise ValueError('Duplicate grid cell')
        seen.add((lat, lon))
        field = math.hypot(x, y)
        # 1 mV/km = 1 microvolt/m. Multiply by sigma in S/m to obtain microamps/m².
        proxy = field / RHO
        rows.append([lat, lon, f'{field:.3g} mV/km · Q{q}',
                     f'Ex {x:g} · Ey {y:g} mV/km · experimental |J| {proxy:.3g} µA/m² at 50 Ω·m',
                     stamp])
    if not rows:
        raise ValueError('No valid field cells')
    return dict(source='NOAA SWPC · 3D EMTF', url=PRODUCT,
                coverage='US survey grid · 0.5° · Q = source quality flag · modeled E, experimental current proxy at assumed 50 Ω·m',
                rows=rows)


def collect():
    index = _index()
    stamp = max(index)
    return _frame(stamp, index[stamp])


def history():
    """Four earlier hourly samples, oldest first. Skip gaps over two minutes."""
    index = _index()
    latest = max(index)
    for hours in range(4, 0, -1):
        target = latest - hours * 3600
        stamp = min(index, key=lambda t: abs(t - target))
        if abs(stamp - target) <= 120:
            yield _frame(stamp, index[stamp])

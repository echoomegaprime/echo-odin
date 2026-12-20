"""NOAA USCRN volumetric water content, 5 cm beneath the surface."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.request import Request, urlopen

URL = 'https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/'
SITES = """TX_Monahans_6_ENE TX_Bronte_11_NNE TX_Muleshoe_19_S TX_Austin_33_NW
TX_Edinburg_17_NNE TX_Palestine_6_WNW TX_Panther_Junction_2_N TX_Port_Aransas_32_NNE
CA_Bodega_6_WSW CA_Fallbrook_5_NE CA_Merced_23_WSW CA_Redding_12_WNW
CA_Santa_Barbara_11_W CA_Stovepipe_Wells_1_SW CA_Yosemite_Village_12_W""".split()


def station(site):
    now = datetime.now(timezone.utc)
    year = now.year
    url = URL + f'{year}/CRNH0203-{year}-{site}.txt'
    try:
        with urlopen(Request(url, headers={'Range': 'bytes=-7000', 'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'}), timeout=8) as r:
            if r.status != 206 and int(r.headers.get('Content-Length',999999)) > 7000:
                return
            data = r.read(7000)
        for line in reversed(data.decode('ascii').splitlines()):
            v = line.split()
            if len(v) != 38 or len(v[0]) != 5:
                continue
            lon, lat, water = map(float, (v[6], v[7], v[28]))
            if not (0 <= water <= 1 and -90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            t = int(datetime.strptime(v[1]+v[2], '%Y%m%d%H%M').replace(tzinfo=timezone.utc).timestamp())
            if 0 <= now.timestamp()-t < 86400:
                return [lat, lon, site.replace('_',' ') + f' · {water:.1%}',
                        f'5 cm soil moisture · {water:.3f} m³/m³ volumetric water content · station {v[0]} · hourly USCRN observation', t, url]
    except (OSError, ValueError):
        return


def collect():
    with ThreadPoolExecutor(8) as pool:
        rows = list(filter(None, pool.map(station, SITES)))
    if not rows:
        raise ValueError('No recent valid USCRN soil observations')
    return dict(source='NOAA NCEI · USCRN', url=URL+'README.txt',
                coverage=f'{len(rows)}/{len(SITES)} Texas and California reference sites · latest valid sample within 24 hours · point readings only', rows=rows)

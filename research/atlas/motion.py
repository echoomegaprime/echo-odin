"""Seven-day point displacements in UNR's global IGS20 frame."""
import math
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

URL = 'https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/IGS20/'
SITES = 'PTVL CCJ2 HIKB TXOE TXSO TXAD P671 P661 P268 P332'.split()


def station(site):
    url = URL + site + '.tenv3'
    try:
        with urlopen(Request(url, headers={'Range': 'bytes=-14000'}), timeout=9) as r:
            data = r.read(8000001)
        if len(data) > 8000000:
            return
        days = {}
        for line in data[-14000:].decode('ascii').splitlines():
            v = line.split()
            if len(v) != 23 or v[0] != site:
                continue
            t = (int(v[3]) - 40587) * 86400
            if not 0 <= time.time() - t < 75 * 86400:
                continue
            pos = [float(v[i]) + float(v[i+1]) for i in (7, 9, 11)]
            sigma = [float(x) * 1000 for x in v[14:17]]
            lat, lon = map(float, v[20:22])
            if all(map(math.isfinite, pos + sigma + [lat, lon])) and min(sigma)>0:
                days[t] = pos, sigma, lat, lon, v[6], v[13]
        for t in sorted(days, reverse=True):
            old = days.get(t - 604800)
            new = days[t]
            if old and old[4:] == new[4:]:
                diff = ' / '.join(f'{(a-b)*1000:+.1f}' for a,b in zip(new[0],old[0]))
                err = ' / '.join(f'{math.hypot(a,b):.1f}' for a,b in zip(new[1],old[1]))
                return [new[2], (new[3]+180)%360-180, site+' · delayed GNSS',
                        f'7-day E / N / up change {diff} mm · formal 1σ {err} mm assuming independent days. IGS20 includes plate motion and station noise.', t, url]
    except (OSError, ValueError):
        return


def collect():
    with ThreadPoolExecutor(6) as pool:
        rows = list(filter(None, pool.map(station, SITES)))
    if not rows:
        raise ValueError('No usable IGS20 weekly pairs')
    return dict(source='Nevada Geodetic Laboratory · UNR IGS20', url=URL,
                coverage=f'{len(rows)}/{len(SITES)} selected stations · delayed daily solutions, up to 75 days old · no quake prediction', rows=rows)

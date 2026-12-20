"""NOAA NDBC Voluntary Observing Ships. Each point is a report, not a track."""
from datetime import datetime, timezone
import re
import time
import requests

URL = 'https://www.ndbc.noaa.gov/ship_obs.php?uom=E&time=2'


def parse(page, now):
    m = re.search(r'observations from (\d+/\d+/\d+ \d{4}) GMT to (\d+/\d+/\d+ \d{4}) GMT',page)
    if not m or 'kts' not in page or '&deg;F' not in page:
        raise ValueError('NDBC date or units unavailable')
    start,end = [int(datetime.strptime(s,'%m/%d/%Y %H%M').replace(tzinfo=timezone.utc).timestamp()) for s in m.groups()]
    if not 0<=end-start<=10800 or not -60<=now-end<3600:
        raise ValueError('NDBC clock outside report window')
    rows=[]
    for line in re.findall(r'<span>(SHIP\s+[^<]+)',page):
        cols = line.split()
        if len(cols)<13:
            continue
        try:
            hour,lat,lon=int(cols[1]),float(cols[2]),float(cols[3])
        except ValueError:
            continue
        if not (0<=hour<24 and abs(lat)<=90 and abs(lon)<=180):
            continue
        stamp=end//86400*86400+hour*3600
        if stamp>end:
            stamp-=86400
        if stamp<start or not 0<=now-stamp<10800:
            continue
        parts=['Anonymous ship report · UTC hour']
        for i,unit,lo,hi in [(5,'kt wind',0,250),(7,'ft waves',0,150),(9,'inHg',24,33),(11,'°F air',-130,140),(12,'°F water',25,115)]:
            try:
                val=float(cols[i])
            except ValueError:
                continue
            if lo<=val<=hi:
                parts.append(f'{val:g} {unit}')
        rows.append([lat,lon,'Ship weather observation',' · '.join(parts),stamp])
    if not rows:
        raise ValueError('No fresh voluntary ship reports')
    return dict(source='NOAA NDBC · Voluntary Observing Ships',url=URL,
                coverage='Worldwide ship weather reports, past 3 UTC hours. Anonymous, approximate locations. Repeat reports possible. No AIS identity or navigation use.',
                rows=rows)


def collect():
    r=requests.get(URL,timeout=12,headers={'User-Agent':'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    r.raise_for_status()
    return parse(r.text,time.time())

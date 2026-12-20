"""Public selected commercial broadcasts, ODbL 1.0, separate from regional air.
One request per 900 s + regional 240 s = 456/day/IP against 500 anonymous.
"""
import time
import requests
from air import AIRLINES, CALLSIGN, JETS, valid

CARRIERS = AIRLINES | set('RYR EZY EJU EZS WZZ WMT IGO AIC AXB GLO TAM AZU VLG PGT JST JJP VOZ ETD UAE ABY SAA ETH KQA RAM MSR SAS FIN ICE SWR TAP ITY EIN BEL EWG AUA AEE VJC AIQ AXM MAS THA PAL CES CCA CSN HDA CAL GIA LNI BTK SXS FDB LOT'.split())
MODELS = ('A320','B738','A20N','A321','B38M','A21N','B789','B77W')


def parse(data, now, model):
    at = data['now']
    if not valid(at) or model not in MODELS:
        raise ValueError('Invalid snapshot')
    if at > 1e12:
        at /= 1000
    if not -10 <= now-at <= 120:
        raise ValueError('Expired aircraft snapshot')
    rows = {}
    for p in data['ac']:
        if p.get('type') != 'adsb_icao' or p.get('dbFlags',0) != 0 or p.get('t') != model:
            continue
        name = (p.get('flight') or '').strip()
        if name[:3] not in CARRIERS or not CALLSIGN.fullmatch(name) or not JETS.fullmatch(model):
            continue
        lat, lon, age, alt = (p.get(k) for k in ('lat','lon','seen_pos','alt_baro'))
        if not all(map(valid,(lat,lon,age,alt))):
            continue
        if not (abs(lat)<=90 and abs(lon)<=180 and 0<=age<=60 and now-at+age<=120 and 0<alt<60000):
            continue
        stamp = int(at-age)
        if name in rows and rows[name][4]>=stamp:
            continue
        detail = f'{model} · {alt:,.0f} ft barometric'
        for k, maximum, label in [('gs',801,'kt'),('track',360,'° track')]:
            v = p.get(k)
            if valid(v) and 0<=v<maximum:
                detail += f' · {v:.0f} {label}'
        rows[name] = [round(lat,4),round(lon,4),name,detail,stamp]
    if not rows:
        raise ValueError('No eligible broadcasts')
    return dict(source='ADSB.lol · ODbL 1.0',url='https://www.adsb.lol/docs/open-data/api',
                coverage=f'Worldwide receiver sample · {model} only. Aircraft type rotates every 15 min. Selected airline broadcasts, no interpolation. Unsuitable for navigation.',
                rows=sorted(rows.values(),key=lambda r:r[2]))


def collect():
    model = MODELS[int(time.time()//900)%len(MODELS)]
    r = requests.get('https://api.adsb.lol/v2/type/'+model,timeout=12,
                     headers={'User-Agent':'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    r.raise_for_status()
    return parse(r.json(),time.time(),model)

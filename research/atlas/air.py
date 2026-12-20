"""Selected airborne airline broadcasts. One public ADSB.lol request every >=210 s.

Publish air observations as a separately downloadable ODbL 1.0 dataset.
https://www.adsb.lol/docs/open-data/api limits anonymous use to 500/day/IP.
https://opendatacommons.org/licenses/odbl/1-0/
"""
import math
import re
import time

import requests

URL = 'https://api.adsb.lol/v2/lat/32.45/lon/-99.75/dist/250'
# Positive airline and airliner allowlists, never publish a registration or hex.
AIRLINES = frozenset('AAL SWA DAL UAL JBU ASA FFT NKS SKW ENY ASH RPA UCA JIA PDT EDV GJS QXE CPZ AAY SCX ACA WJA AMX VOI VIV BAW AFR KLM DLH IBE QFA UAE QTR THY JAL ANA KAL CPA SIA ANZ EVA AAR SVA CMP AVA LRC'.split())
JETS = re.compile(r'A(?:31[89]|32[01]|2[01]N|19N|33[0239]|35[9K]|388)|B(?:73[456789]|3[789]M|75[237]|76[34]|77[23WL]|78[89X]|74[48]|CS[13])|E(?:170|190|75[LS]|45X|145|290|295)|CRJ[279X]')
CALLSIGN = re.compile(r'[A-Z]{3}[0-9]{1,4}[A-Z]?')


def valid(v):
    return type(v) in (int, float) and math.isfinite(v)


def parse(data, now):
    at = data['now']
    if not valid(at):
        raise ValueError('Missing ADSB.lol clock')
    if at > 1e12:
        at /= 1000
    if not -10 <= now - at <= 120:
        raise ValueError('Stale ADSB.lol snapshot')
    rows = {}
    for p in data['ac']:
        if p.get('type') != 'adsb_icao' or p.get('dbFlags', 0) != 0:
            continue
        flight, model = (p.get('flight') or '').strip(), p.get('t') or ''
        if flight[:3] not in AIRLINES or not CALLSIGN.fullmatch(flight) or not JETS.fullmatch(model):
            continue
        lat, lon, age, alt, distance = (p.get(k) for k in ('lat','lon','seen_pos','alt_baro','dst'))
        if not all(map(valid, (lat, lon, age, alt, distance))):
            continue
        if not (0 <= distance <= 250 and abs(lat) <= 90 and abs(lon) <= 180 and
                0 <= age <= 60 and 0 < alt < 60000 and now - at + age <= 120):
            continue
        stamp = int(at - age)
        if flight in rows and rows[flight][4] >= stamp:
            continue
        speed, track = p.get('gs'), p.get('track')
        detail = f'{model} · {alt:,.0f} ft barometric'
        if valid(speed) and 0 <= speed <= 800:
            detail += f' · {speed:.0f} kt'
        if valid(track) and 0 <= track < 360:
            detail += f' · track {track:.0f}°'
        rows[flight] = [round(lat, 4), round(lon, 4), flight, detail, stamp]
    if not rows:
        raise ValueError('No fresh matching airline broadcasts')
    return dict(source='ADSB.lol · ODbL 1.0', url='https://www.adsb.lol/docs/open-data/free-adsb-api',
                coverage='Selected airborne airliners within 250 nmi of Abilene, Texas. ADS-B snapshots only. No extrapolation. Unsuitable for navigation.',
                rows=sorted(rows.values(), key=lambda r: r[2])[:5000])


def collect():
    r = requests.get(URL, timeout=12, headers={'User-Agent': 'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
    r.raise_for_status()
    return parse(r.json(), time.time())


if __name__ == '__main__':
    snapshot = collect()
    records = snapshot['rows']
    assert len({p[2] for p in records}) == len(records)
    assert all(len(p) == 5 and 0 <= time.time()-p[4] <= 121 for p in records)
    print(len(records), 'airline callsigns, oldest age (s)', int(time.time())-min(p[4] for p in records))

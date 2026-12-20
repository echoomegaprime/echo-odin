"""Public camera directories. Refresh hourly. No image archives.

Caltrans https://cwwp2.dot.ca.gov/closed-circuit-television-cameras.html
City of Austin public domain https://data.austintexas.gov/d/b4k4-adkb
"""
import csv,hashlib
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

CAL = 'https://cwwp2.dot.ca.gov/'
TX = 'https://data.austintexas.gov/'
CAL_INFO = CAL+'closed-circuit-television-cameras.html'
TX_INFO = TX+'d/b4k4-adkb'
CAL_IMAGE = re.compile(r'https://cwwp2\.dot\.ca\.gov/data/d[0-9]+/cctv/image/[A-Za-z0-9_./-]+\.jpe?g',re.I)
TX_IMAGE = re.compile(r'https://cctv\.austinmobility\.io/image/[0-9]+\.jpg')


def _district(n):
    url=(CAL+f'data/d{n}/cctv/cctvStatusD{n:02d}.csv' if n else
         TX+'resource/b4k4-adkb.json?$limit=5000&$order=camera_id')
    try:
        res=requests.get(url,timeout=(3,6),headers={'User-Agent':'ODINTHOR/1.0 (+https://odinthor.echo-op.com)'})
        res.raise_for_status()
        rows=csv.DictReader(io.StringIO(res.content.decode('utf-8-sig',errors='replace'))) if n else res.json()
        stamp=int(time.time())
        out=[]
        for r in rows:
            try:
                if n:
                    if r['inService'].strip().lower()!='true':
                        continue
                    lat,lon=float(r['latitude']),float(r['longitude'])
                    link=r['currentImageURL'].strip()
                    if not (32<=lat<=42.1 and -125<=lon<=-114 and CAL_IMAGE.fullmatch(link) and '..' not in link):
                        continue
                    label='CA · '+r['locationName'].strip()
                    agency='Caltrans D'+str(n)
                else:
                    if r['camera_status']!='TURNED_ON' or r['location_type']!='ROADWAY':
                        continue
                    lon,lat=map(float,r['location']['coordinates'])
                    link=r['screenshot_address'].strip()
                    if not (29<=lat<=31 and -99<=lon<=-97 and TX_IMAGE.fullmatch(link)):
                        continue
                    label='Austin TX · '+r['location_name'].strip()
                    agency='City of Austin, Texas · data.austintexas.gov'
                out.append([lat,lon,label[:96],agency+' · directory check time only · image may be delayed or offline',stamp,link])
            except (KeyError,TypeError,ValueError,AttributeError):
                continue
        return out
    except (requests.RequestException,csv.Error,ValueError):
        return []


def permian():
    rows=[]
    try:
        r=requests.get('https://its.txdot.gov/its/DistrictIts/GetCctvStatusListByDistrict?districtCode=ODA',timeout=12)
        r.raise_for_status()
        stamp=int(time.time())
        for group in r.json()['roadwayCctvStatuses'].values():
            for c in group:
                lat,lon=c['latitude'],c['longitude']
                if not (31.73<=lat<=32.16 and -102.56<=lon<=-101.90):continue
                if not c.get('hasSnapshot') or c.get('statusDescription')!='Device Online':continue
                name=c['icd_Id']
                if not name or len(name)>110:continue
                city='Midland' if lon>=-102.28 else 'Odessa'
                link='https://odinthor.echo-op.com/globe/permian/'+hashlib.sha256(name.encode()).hexdigest()[:24]+'.jpg'
                rows.append([lat,lon,city+' area · '+name,'TxDOT · roadway camera · directory time only',stamp,link])
    except (requests.RequestException,ValueError,KeyError,TypeError):return []
    return rows


def collect():
    with ThreadPoolExecutor(max_workers=4) as pool:
        west=pool.submit(permian)
        austin,*ca=pool.map(_district,range(13))
    local=west.result()
    by_url={r[5]:r for group in [local,austin,*ca] for r in group}
    if not by_url:
        raise RuntimeError('No public traffic camera directories available')
    return dict(source='Caltrans CWWP2 · City of Austin, Texas',
                url=CAL_INFO if any(ca) else TX_INFO,
                coverage=f'TxDOT Midland–Odessa {len(local)} · Austin TX {len(austin)} · California {sum(map(bool,ca))}/12 districts · directory times only. Links open current images, never archived footage.',
                rows=list(by_url.values()))

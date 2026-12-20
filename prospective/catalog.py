import requests,time,datetime as dt,json,math,hashlib
from pathlib import Path
root=Path.home()/'odinthor/prospect'
zones=[('Vanuatu',-13.9,167.1),('Japan Izu/Bonin',30.5,140.8),('NZ Hikurangi',-37.6,178.3),('Midland',32,-102.1),('California target',40.2,-121.4)]
def iso(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def stamp(s):return int(dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp())
def save(p,d):
 t=p.with_suffix('.temp');t.write_text(json.dumps(d,allow_nan=False,separators=(',',':')));t.replace(p)
def query(start,end):
 r=requests.get('https://earthquake.usgs.gov/fdsnws/event/1/query',params=dict(format='geojson',starttime=iso(start),endtime=iso(end),minmagnitude=5,eventtype='earthquake',orderby='time-asc'),timeout=30)
 r.raise_for_status();d=r.json();m=d['metadata'];fs=d['features']
 if m['count']!=len(fs) or len(fs)>=20000 or m['generated']/1000<end:raise ValueError('coverage')
 return [(f['id'],f['properties']['time']/1000,*f['geometry']['coordinates'][:2],f['properties']['mag']) for f in fs if start<=f['properties']['time']/1000<end]
def inside(q,z):
 _,lat,lon=z
 return 2*6371*math.asin(min(1,math.sqrt(math.sin(math.radians(q[3]-lat)/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(q[3]))*math.sin(math.radians(q[2]-lon)/2)**2)))<=300
if __name__=='__main__':
 start=stamp('2021-12-20T00:00:00Z');end=stamp('2026-12-20T00:00:00Z')
 data=query(start,end);print(len(data));assert len(data)>4000
 p=root/'training.json'
 if not p.exists():save(p,dict(start=start,end=end,events=data))

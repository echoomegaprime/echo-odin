import requests
def collect():
    url='https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson'
    r=requests.get(url,timeout=15)
    r.raise_for_status()
    rows=[]
    for f in r.json()['features']:
        p=f['properties']
        if p['type']!='earthquake' or p['mag']<2.5:continue
        lon,lat,z=f['geometry']['coordinates']
        rows.append([lat,lon,f"M{p['mag']} · {p['place']}",f"Depth {z} km · {p['status']}",int(p['time']/1000),p['url']])
    return dict(source='USGS',url=url,coverage='Worldwide catalog · M2.5+ reported over the last day',rows=rows)

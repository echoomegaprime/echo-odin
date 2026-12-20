from replay import *
import re
now=int(time.time())
def get(u):
 if not u.startswith('https://earthquake.usgs.gov/'):raise ValueError('source')
 r=requests.get(u,timeout=10);r.raise_for_status();return r.json()
out=[]
for f in get('https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&producttype=oaf&limit=5')['features']:
 try:
  if not re.fullmatch('[a-zA-Z0-9_-]+',f['id']):continue
  e=get(f['properties']['detail'])['properties']
  p=e['products']['oaf'][0]
  if p['status']=='DELETE':continue
  j=get(p['contents']['forecast.json']['url'])
  if j['expireTime']<=now*1000:continue
  w=next(v for v in j['forecast'] if v['label']=='1 Day' and v['timeStart']<=now*1000<v['timeEnd'])
  prob=next(x['probability'] for x in w['bins'] if x['magnitude']==5)
  assert 0<=prob<=1
  out.append(dict(title=e['title'],model=j['model']['name'],start=w['timeStart']//1000,end=w['timeEnd']//1000,expires=j['expireTime']//1000,prob=prob,id=f['id']))
 except Exception as e:print(f['id'],type(e).__name__)
print('USGS products',len(out))
save(Path('../public/globe/data/after.json'),dict(at=now,rows=out))

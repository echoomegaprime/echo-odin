from catalog import zones,stamp,math
def finite(x):
 return type(x) in (int,float) and math.isfinite(x)
def unit(x):
 return finite(x) and 0<=x<=1
def validate(kind,t,d):
 if type(t)!=int or t%3600:raise ValueError('hour')
 if kind=='issue':
  if not 300<=t-d['issued']<=1800 or not 0<=d['issued']-stamp(d['source'])<=900:raise ValueError('freshness')
  if list(map(tuple,d['zones']))!=zones:raise ValueError('geometry')
  for z,r in zip(zones,d['rows'],strict=True):
   if r['zone']!=z[0] or not unit(r['sat']) or r['flag'] is not (r['sat']>=.8):raise ValueError('signal')
   p=r['prob']
   if set(p)!={'rate','cluster','odin','solar','lunar','terminator'} or not all(map(unit,p.values())):raise ValueError('probabilities')
  return
 if kind!='outcome' or type(d['checked'])!=int or d['checked']<t+90000 or not isinstance(d['events'],list):raise ValueError('outcome')
 seen=set()
 for i,s,x,y,m in d['events']:
  if not isinstance(i,str) or not i.strip() or i in seen or not all(map(finite,(s,x,y,m))) or not (t<=s<t+3600 and abs(x)<=180 and abs(y)<=90 and m>=5):raise ValueError('event')
  seen.add(i)

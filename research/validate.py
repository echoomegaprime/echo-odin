from compare import *
d=json.loads((dest/'replay.json').read_text())
assert sum(r['events'] for r in d['rows'])==593 and sum(r['n'] for r in d['rows'])==438360
assert abs(d['skill']-(1-sum(r['decay'] for r in d['rows'])/sum(r['base'] for r in d['rows'])))<1e-10
assert all(sum(x['n'] for x in r['years'])==r['events'] for r in d['rows'])
assert all(risk(1,r['params'])>risk(24,r['params'])>risk(1000,r['params']) for r in d['rows'])
assert metrics([])=={}
# Exercise the scoring paths on prior seismicity only, without inserting any records.
history=load()
rows=[]
for i,z in enumerate(zones):
 times=[q[1] for q in history if inside(q,z)];par=d['rows'][i]['params']
 hrs={int(t//3600)*3600 for t in times};last=0
 for t in range(stamp('2016-01-01T00:00:00Z'),stamp('2017-01-01T00:00:00Z'),3600):
  if t-7200 in hrs:last=t-7200
  rows.append((t,z[0],int(t in hrs),t-7200 in hrs,dict(decay=float(risk((t-last)/3600,par)))))
m=metrics(sorted(rows))
assert m['n']==43920 and sum(v[0] for v in m['models']['decay']['bins'])==m['n']
assert sum(c[1] for c in m['clusters'])==sum(x[3] and not x[2] for x in rows)
assert abs(m['models']['decay']['brier']-sum((x[2]-x[4]['decay'])**2 for x in rows)/len(rows))<1e-10
print('PASS',m['n'],m['events'],m['clusters'])

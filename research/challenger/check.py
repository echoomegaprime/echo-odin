"""Read-only checks against real frozen issues, published IMF entry and training catalog."""
import run,json,time
from run import STATE,ROOT,stamp
x=json.loads(min(STATE.glob('[0-9]*.json')).read_text())
t=x['t']
a,_=run.signed(t,'issue')
rows=list(run.models(a,x['flags']))
assert len(rows)==5
for z,m in rows:
    if z[0] not in x['flags']:
        assert m['baseline']==m['experimental'] and m['original']==m['combined']
d=json.loads((ROOT/'research/jason/event.json').read_text())
entries=d['auto_imf']['entries']
start=stamp(entries[0]['window_start_utc'])
h=(start//3600+1)*3600
assert run.match(entries,h,start)==['Japan Izu/Bonin']
assert not run.match(entries,h-3600,start)
assert not run.match(entries,h+23*3600,start)
try:run.select(dict(live=x['live'],auto_imf=dict(entries=x['entries'])),t,t+3600)
except ValueError:pass
else:raise AssertionError('stale input accepted')
assert run.metrics([])['brier'] is None
history=json.loads((STATE.parent/'prospect/training.json').read_text())['events']
# Algebra check on real binary USGS outcomes and empirical event frequency.
z=run.zones[0]
observed=[run.inside(q,z) for q in history]
p=sum(observed)/len(observed)
v=run.metrics([(p,False,y,None) for y in observed])
assert 0<p<1 and abs(v['brier']-p*(1-p))<1e-10
assert v['misses']==sum(observed) and v['quiet']==len(observed)-sum(observed)
assert v['calibration']['observed']==p
report=run.report(int(time.time()),'check')
assert report['issued']==report['scored']+report['pending']>=1
assert all(s['n']==5*report['scored'] for s in report['models'].values())
print('PASS real signed issue, five zones, IMF full-hour and partial boundaries, stale rejection, grading algebra on',len(history),'catalog events, paired counts')

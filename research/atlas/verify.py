"""Run against the real archive directory, without sending new provider requests."""
import json,sys,time,math
from pathlib import Path
from refresh import cfg,link
folder=Path(sys.argv[1])
now=time.time()
for key, (cadence,limit) in cfg.items():
    m=json.loads((folder/(key+'.json')).read_text())
    assert m['frames'] and m['frames']==sorted(set(m['frames']))
    assert not m['error'],key
    for ts in m['frames']:
        d=json.loads((folder/f'{key}-{ts}.json').read_text())
        assert d['at']==ts and d['key']==key and link(d['url']) and d['coverage']
        assert d['latest']==max(r[4] for r in d['rows'])
        for r in d['rows']:
            assert len(r) in (5,6) and abs(r[0])<=90 and abs(r[1])<=180 and r[2] and r[4]<=ts+60
            if len(r)==6:assert link(r[5])
            if key=='cam':assert len(r)==6
            if key=='field':assert math.isfinite(float(r[2].split()[0]))
    assert now-d['latest']<limit,key
    print(key,len(m['frames']),len(d['rows']),int(now-d['latest']))
print('PASS')

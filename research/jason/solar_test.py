"""Integration test with real NOAA and NASA observations. Requires network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re

import solar

def check():
    with TemporaryDirectory() as scratch:
        path=Path(scratch)/'test.json'
        d=solar.publish(path)
        assert json.loads(path.read_text())==d
        assert all(meta['status']=='ok' for meta in d['sources'].values()), d['sources']
        assert d['goes']['flux']>0 and d['goes']['flare_class']==solar.flux_class(d['goes']['flux'])
        assert len({e['begin_utc'] for e in d['flares']})==len(d['flares'])
        assert d['latest']['begin_utc'] in {e['begin_utc'] for e in d['flares']}
        for e in d['flares']:
            assert not e['end_utc'] or e['end_utc']>=e['begin_utc']
            if e['active']:
                assert e['end_utc'] is None and e['begin_utc']==d['latest']['begin_utc']
        for e in d['alerts']:
            assert re.match('^(CONTINUED )?ALERT:',e['title'],re.I)
        for e in d['arrivals']:
            assert e['id'] and solar.utc(e['time_utc']) and solar.utc(e['issued_utc'])
        cached=solar.publish(path)
        for key in ['donki','flares']:
            assert cached['sources'][key]['status']=='cached'
            assert cached['sources'][key]['fetched_utc']==d['sources'][key]['fetched_utc']
        assert cached['arrivals']==d['arrivals']
        assert len(list(Path(scratch).iterdir()))==1
        print('PASS · live sources, active-event checks, bulletin filter, atomic publication and cache',
              {k:len(d[k]) for k in ('flares','alerts','arrivals')})

if __name__=='__main__':
    check()

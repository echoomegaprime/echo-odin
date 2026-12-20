from issue import *
import gzip
snap=(root.parent/'site/snapshot.json').read_bytes()
d=json.loads(snap);t=stamp(d['updated_utc'])
if not 0<=time.time()-t<=900:raise ValueError('stale snapshot')
folder=root/'snapshots';folder.mkdir(exist_ok=True)
path=folder/(str(t)+'-'+hashlib.sha256(json.dumps([d['zones'],d['sun']],sort_keys=True).encode()).hexdigest()[:16]+'.gz')
if not path.exists():
 with path.open('xb') as f:f.write(gzip.compress(snap))
issue()

"""Replay actual feed events, no provider sends or device enrollment."""
from dispatch import *
import tempfile
import notice
data=json.loads(FEED.read_text())
db=sqlite3.connect(':memory:')
latest=utc(data['latest']['begin_utc'])
sample=dict(data,updated_utc=latest.isoformat())
for _ in range(2):capture(db,sample,latest)
n=db.execute("select count(*) from queue where event like 'flare:%'").fetchone()[0]
assert n>=2 and n%2==0
assert db.execute('select count(distinct mid) from queue').fetchone()==db.execute('select count(*) from queue').fetchone()
capture(db,sample,latest+datetime.timedelta(hours=3))
assert not db.execute("select 1 from queue where state='pending'").fetchone()
with tempfile.TemporaryDirectory() as td:
 notice.ROOT=Path(td)
 notice.setup()
 with notice.store() as c:
  assert not c.execute('select * from solar_optin').fetchall()
  notice.clean(c,int(time.time()))
print('PASS independent slots, duplicate suppression, expiration, opt-in default off')

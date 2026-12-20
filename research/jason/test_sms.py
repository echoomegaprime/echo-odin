import sqlite3,sys,json
from sms import process,utc,events
from datetime import timedelta
d=json.load(open(sys.argv[1]))
now=utc(d['updated_utc'])
db=sqlite3.connect(':memory:')
assert not list(events(d,now+timedelta(days=1)))
a=process(d,db,now)
assert process(d,db,now)==a
assert db.execute('select count(*) from logs').fetchone()[0]==1
print('Read-only replay',len(d['flares']),'catalog entries. Pending slots:',a)

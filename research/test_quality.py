from compare import *
from quality import validate
from recheck import changes
import copy,unittest
class Checks(unittest.TestCase):
 def test_receipts(self):
  a,b=read(sqlite3.connect('file:'+str(root/'forecast.sqlite')+'?mode=ro',uri=True))
  t=max(a)
  for mutate in [lambda d:d['rows'].pop(),lambda d:d['rows'].reverse(),lambda d:d['rows'][0]['prob'].update(rate=None),lambda d:d.update(issued=t)]:
   d=copy.deepcopy(a[t]);mutate(d)
   with self.assertRaises(ValueError):validate('issue',t,d)
 def test_event(self):
  q=next(q for q in json.loads((root/'training.json').read_text())['events'] if inside(q,zones[0]))
  t=int(q[1]//3600)*3600
  validate('outcome',t,dict(checked=t+90000,events=[q]))
  self.assertIn(zones[0][0],changes([q],[]))
  self.assertFalse(changes([q],[q]))
  with self.assertRaises(ValueError):validate('outcome',t,dict(checked=t+90000,events=[q,q]))
 def test_order(self):
  a,_=read(sqlite3.connect('file:'+str(root/'forecast.sqlite')+'?mode=ro',uri=True))
  rows=[(t,r['zone'],0,r['flag'],r['prob']) for t,d in a.items() for r in d['rows']]
  self.assertEqual(metrics(rows),metrics(rows[::-1]))
  with self.assertRaises(ValueError):metrics(rows+rows)
if __name__=='__main__':unittest.main()

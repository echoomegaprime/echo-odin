import sys
sys.path.insert(0,'../prospective')
from catalog import *
p=root/'archive';p.mkdir(exist_ok=True)
for yr in range(2000,2026,5):
 start=stamp(str(yr)+'-01-01T00:00:00Z');end=stamp(str(min(yr+5,2026))+'-01-01T00:00:00Z')
 f=p/str(yr)
 if not f.exists():
  rows=query(start,end);print(yr,len(rows));assert len(rows)>800;save(f,rows);time.sleep(1)

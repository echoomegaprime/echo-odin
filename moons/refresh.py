import subprocess,sys
for task in ['vectors.py','pack.py','belts.py']:
 subprocess.run([sys.executable,'-B',task],check=True)
import time,json
from pathlib import Path
now=time.time()
n=sum(1 for f in Path('../public/globe/data').glob('orbit-*.json') if f.stat().st_mtime>now-10800)
print('Updated vectors',n)
if n<475:raise SystemExit('Incomplete refresh. Previous files remain usable only within their date range.')

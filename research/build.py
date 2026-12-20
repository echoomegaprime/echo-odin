from pathlib import Path
import subprocess
s=subprocess.check_output(['git','show','b3ad674:public/globe/watch/index.html']).decode()
assert s.count('<main>')==1
Path('../preview/globe/watch/index.html').write_text(s.replace('<main>','<p><a href="#lab">Research lab · model tests, radar, buoys and aftershock outlooks ↓</a></p><main>').replace('</main>','</main>'+Path('panel.html').read_text()))

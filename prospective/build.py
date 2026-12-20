from pathlib import Path
import subprocess
s=subprocess.check_output(['git','show','a816d6d:public/globe/watch/index.html']).decode()
assert s.count('<main>')==1
Path('../preview/globe/watch/index.html').write_text(s.replace('<main>',Path('panel.html').read_text()+'<main>'))

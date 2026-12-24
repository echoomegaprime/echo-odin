#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p stage/globe
node_modules/.bin/esbuild grid.js --bundle --minify --target=es2020 --legal-comments=eof --outfile=stage/globe/odin-grid.js
cat LICENSE node_modules/three/LICENSE >stage/globe/odin-notices.txt
python3 - <<'PY'
from pathlib import Path
p=Path('../../public/globe/index.html').read_text()
tag='<script defer src="/globe/odin-grid.js?v=20261224-3"></script>'
p=p.replace('odin-grid.js?v=20261220-1','odin-grid.js?v=20261224-3')
if 'odin-grid.js' not in p:p=p.replace('</body>',tag+'\n</body>')
assert p.count('odin-grid.js')==1
Path('stage/globe/index.html').write_text(p)
PY
# Keep bundled GLSL indentation consistent.
sed -i 's/[[:blank:]]*$//;s/\t/  /g' stage/globe/odin-grid.js

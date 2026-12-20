#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p stage/globe
export NODE_PATH=$PWD/../jason/node_modules
../jason/node_modules/.bin/esbuild atlas.js --bundle --minify --target=es2022 --legal-comments=eof --outfile=stage/globe/atlas.js
sed -i 's/[[:blank:]]*$//;s/\t/  /g' stage/globe/atlas.js
python3 - <<'PY'
from pathlib import Path
import hashlib,re
p=Path('../../public/globe/index.html').read_text()
v=hashlib.sha256(Path('stage/globe/atlas.js').read_bytes()).hexdigest()[:10]
tag=f'<script defer src="/globe/atlas.js?v={v}"></script>'
p=re.sub(r'<script defer src="/globe/atlas\.js[^"]*"></script>\n?', '', p)
p=p.replace('</body>',tag+'\n</body>')
assert p.count('/globe/atlas.js')==1
Path('stage/globe/index.html').write_text(p)
PY

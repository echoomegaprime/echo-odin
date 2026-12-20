import sys,os
from pathlib import Path
sys.path.insert(0,str(Path('site_runtime').resolve()))
sys.path.insert(0,str(Path('preview').resolve()))
import notice,serve
notice.ORIGIN='http://127.0.0.1:18797'
serve.ROOT=Path.cwd()
class Handler(serve.PublicHandler):
 def dispatch(self):
  if self.path in ('/globe/watch/','/globe/watch/offline.js'):
   data=Path('preview/globe/watch/'+('index.html' if self.path.endswith('/') else 'offline.js')).read_bytes()
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8' if self.path.endswith('/') else 'text/javascript');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  super().dispatch()
 do_GET=dispatch
server=serve.ThreadingHTTPServer(('127.0.0.1',18797),Handler)
server.snapshot=Path.home()/'odinthor/site/snapshot.json'
server.quakes=Path.home()/'odinthor/data/earthquakes.geojson'
server.serve_forever()

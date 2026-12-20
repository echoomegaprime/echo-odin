"""Read-through TxDOT Odessa District stills. Only mapped public road cameras."""
import base64, json, hashlib, threading, time
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
PREFIX='https://odinthor.echo-op.com/globe/permian/'
API='https://its.txdot.gov/its/DistrictIts/GetCctvSnapshotByIcdId'
slots=threading.BoundedSemaphore(4)
cache={}

def key(camera):
    return hashlib.sha256(camera.encode()).hexdigest()[:24]

def directory():
    folder=ROOT/'public/globe/atlas'
    stamp=json.loads((folder/'cam.json').read_text())['frames'][-1]
    if time.time()-stamp>86400:raise ValueError()
    data=json.loads((folder/f'cam-{stamp}.json').read_text())
    return {r[5]:r[2].split(' · ',1)[1] for r in data['rows'] if r[5].startswith(PREFIX)}

def snapshot(camera):
    now=time.monotonic()
    if camera in cache and now-cache[camera][0]<45:return cache[camera][1]
    res=requests.get(API,params={'icdId':camera,'districtCode':'ODA'},timeout=(3,8),allow_redirects=False)
    if res.status_code!=200 or len(res.content)>2500000:raise ValueError()
    d=res.json()
    if d.get('icd_Id')!=camera:raise ValueError()
    jpg=base64.b64decode(d['snippet'],validate=True)
    if not jpg.startswith(b'\xff\xd8\xff') or not jpg.endswith(b'\xff\xd9'):raise ValueError()
    if len(cache)>80:cache.clear()
    cache[camera]=(now,(jpg,str(d.get('timestampFormatted') or 'Unknown')[:40]))
    return cache[camera][1]

def dispatch(h,path):
    if not slots.acquire(False):return h.send_error(503)
    try:
        try:
            camera=directory().get('https://odinthor.echo-op.com'+path)
            if not camera or path!='/globe/permian/'+key(camera)+'.jpg':return h.send_error(404)
            jpg,stamp=snapshot(camera)
        except Exception:
            return h.send_error(503,'TxDOT image unavailable')
        h.send_response(200)
        h.send_header('Content-Type','image/jpeg')
        h.send_header('X-Content-Type-Options','nosniff')
        h.send_header('Cache-Control','private, max-age=30')
        h.send_header('X-TxDOT-Time',''.join(c for c in stamp if 32<=ord(c)<127))
        h.send_header('Content-Length',str(len(jpg)))
        h.end_headers()
        if h.command=='GET':h.wfile.write(jpg)
    finally:slots.release()

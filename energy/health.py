import time,json,base64,concurrent.futures,requests,hashlib
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
feedkey=Ed25519PublicKey.from_public_bytes(base64.b64decode('JYylAxUMPVGJesm3wnX/26TEdUl/lVDNUW0R6Kqn9nI='))
trialkey=Ed25519PublicKey.from_public_bytes(bytes.fromhex('fd4b4054cb7f67e97819c0f4f1d40d440179c75a4ed0d7b18201d86d282d58d1'))
limits=dict(nws=120,usgs=105,PHEB=110,PAAQ=110,at=180,ep=180,cp=180,JTWC=180)
def inspect(k):
 start=time.monotonic()
 try:
  path=k if k.endswith('/') else 'data/'+(k+'.signed' if k in limits else k+'.json')
  r=requests.get('https://odinthor.echo-op.com/globe/'+path,timeout=12,allow_redirects=False)
  if r.status_code!=200:raise ValueError()
  if k.endswith('/'):
   if r.content!=Path('public/globe',k.strip('/'),'index.html').read_bytes():raise ValueError()
  else:
   env=r.json()
   if k in limits:
    raw=base64.b64decode(env['message']);feedkey.verify(base64.b64decode(env['signature']),raw)
    d=json.loads(raw)
    if not d['ok'] or d['feed']!=k or not -10<=time.time()-d['at']<=limits[k]:raise ValueError()
   else:
    raw=env['message'].encode();trialkey.verify(bytes.fromhex(env['signature']),raw);d=json.loads(raw)
    if k=='trial-signed':
     if not -10<=time.time()-d['checked']<300 or sum(z['n'] for z in d['byZone'])!=d['scored'] or d['issued']!=d['pending']+d['scored']:raise ValueError()
    elif not -10<=time.time()-d['at']<600:raise ValueError()
  return [k,round(1000*(time.monotonic()-start))]
 except Exception as e:return [k,type(e).__name__]
with concurrent.futures.ThreadPoolExecutor(5) as pool:
 results=dict(pool.map(inspect,['/','solar/','watch/',*limits,'trial-signed','lab-summary']))
print(json.dumps(results))
if not all(type(v)==int for v in results.values()):raise SystemExit(1)

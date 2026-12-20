"""Probe only public metadata and rejection paths, without subscribing."""
import requests,sys,secrets
base=sys.argv[1];url=base+'/watch-device'
def send(body,origin=base):
 return requests.post(url,json=body,headers={'Origin':origin},allow_redirects=False,timeout=12)
r=send(dict(op='key'))
assert r.status_code==200 and len(r.json()['key'])==87
assert 'no-store' in r.headers.get('Cache-Control','')
assert send(dict(op='key'),'https://example.org').status_code==400
token=secrets.token_urlsafe(32)
assert send(dict(op='status',token=token)).json()=={'status':'off'}
assert send(dict(op='read',token=token,seat=token)).json()=={'rows':[]}
assert send(dict(op='confirm',token=token,challenge=token)).status_code==400
assert send(dict(op='join',token=token,point='',sub={})).status_code==400
print('PASS origin, cache, key, empty enrollment and group, invalid enrollment and confirmation')

from receipts import *
from cryptography.exceptions import InvalidSignature
count=0
for file in (home/'receipts').glob('*.gz'):
 env=json.loads(gzip.decompress(file.read_bytes()))
 msg=base64.b64decode(env['message']);sig=base64.b64decode(env['signature'])
 key.public_key().verify(sig,msg)
 for url,digest in json.loads(msg)['sources']:
  assert sha(gzip.decompress((home/'sources'/(digest+'.gz')).read_bytes()))==digest
 count+=1
assert count>=8
try:key.public_key().verify(sig,msg+b'!')
except InvalidSignature:print('Verified',count,'receipts plus archived sources. Modified payload rejected.')
else:raise AssertionError

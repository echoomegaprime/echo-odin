import ast
import base64,math,json,sys
from pathlib import Path
from fractions import Fraction as F
s=base64.b64decode(Path(sys.argv[1]+'/globe/solar/index.html').read_text().split('machine.srcdoc=')[1].split("atob('")[1].split("'")[0]).decode()
rows=lambda name:ast.literal_eval(s.split('const '+name+'=')[1].splitlines()[0].replace("'",'"'))
rates=[]
for name,a in rows('paths'):
 assert all(type(x)==int and x>0 for x in a) and len(a)%2==0
 rate=math.prod(F(x,y) for x,y in zip(a[::2],a[1::2]))
 rates.append(rate)
assert rates==[F(254,19),F(5,19),F(940,4237),F(1,12),F(19,20),F(1,20)]
assert rates[2]*rates[3]*F(669*19,235)==1
assert rates[1]*rates[4]*4==1 and rates[1]*rates[5]*76==1
for name,a,b,c,d,r,p,q,start in rows('specs'):
 assert F(a*c,b*d)==F(p,q),name
assert 'delta=atan2(.1*sin(theta),1-.1*cos(theta))' in s
for i in range(3600):
 x=math.tau*i/3600
 delta=math.atan2(.1*math.sin(x),1-.1*math.cos(x))
 assert abs(math.sin(x)*math.cos(x+delta)-(math.cos(x)-.1)*math.sin(x+delta))<1e-12
print('PASS 6 trains, 5 planetary ratios, 3600 pin-slot angles')

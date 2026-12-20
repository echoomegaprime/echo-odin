import sys
sys.path.insert(0,'../prospective')
from catalog import *
import numpy as np
from scipy.optimize import minimize
def load():
 return [q for y in range(2000,2026,5) for q in json.loads((root/'archive'/str(y)).read_text())]
def risk(age,params):
 b,k=params
 return 1-np.exp(-b-k*np.log1p(1/(np.asarray(age)+1)))
def run():
 data=load();assert len({q[0] for q in data})==len(data)
 start=stamp('2000-01-01T00:00:00Z')
 cut=(stamp('2016-01-01T00:00:00Z')-start)//3600
 end=(stamp('2026-01-01T00:00:00Z')-start)//3600
 out=[];annual=[]
 for z in zones:
  times=np.array([q[1] for q in data if inside(q,z)])
  y=np.zeros(end);y[((times-start)//3600).astype(int)]=1
  t=start+np.arange(end)*3600
  # Exclude the last hour to match v1's reporting gap.
  ix=np.searchsorted(times,t-3600)-1
  age=np.where(ix>=0,(t-times[ix])/3600,1e10)
  age=np.where(age<=168,age,1e10)
  train=slice(168,cut);test=slice(cut,end);p=(sum(y[train])+.5)/(cut-168+1)
  def loss(x):
   v=risk(age[train],np.exp(x))
   return -np.sum(np.where(y[train],np.log(v),np.log1p(-v)))
  fit=minimize(loss,np.log([p,.07]),bounds=[(-16,-1),(-15,1)],method='L-BFGS-B')
  assert fit.success
  par=np.exp(fit.x);v=risk(age[test],par);a=y[test]
  y0=t[test];annual.append([])
  for year in range(2016,2026):
   mask=(y0>=stamp(str(year)+'-01-01T00:00:00Z'))&(y0<stamp(str(year+1)+'-01-01T00:00:00Z'))
   annual[-1].append([float(((a[mask]-p)**2).sum()),float(((a[mask]-v[mask])**2).sum())])
  out.append(dict(name=z[0],params=list(par),n=len(a),events=int(sum(a)),base=float(np.mean((a-p)**2)),decay=float(np.mean((a-v)**2)),years=[dict(year=i,n=int(sum(a[(t[test]>=stamp(str(i)+'-01-01T00:00:00Z'))&(t[test]<stamp(str(i+1)+'-01-01T00:00:00Z'))]))) for i in range(2016,2026)]))
 a=np.array(annual).sum(axis=0)
 # Resample whole calendar years jointly across all zones.
 sums=a[np.random.default_rng(61220).integers(0,len(a),(5000,len(a)))].sum(axis=1)
 interval=list(np.quantile(1-sums[:,1]/sums[:,0],[.025,.975]))
 skill=float(1-a[:,1].sum()/a[:,0].sum());print(skill,interval)
 save(Path('../public/globe/data/replay.json'),dict(at=int(time.time()),count=len(data),rows=out,skill=skill,interval=interval))
if __name__=='__main__':run()

import csv,glob,numpy as np,sys
D={};tried=0;first={};seed={}
for f in glob.glob('w126/research/variance/results/*.csv'):
  for r in csv.reader(open(f)):
    if r[0]=='B': D.setdefault((r[1],int(r[2])),{})[int(r[3])]=np.array(r[4:],float).reshape(2,6)
    elif r[0]=='E': tried+=int(r[2])
K=sorted(D); A=np.array([[D[k][b] for b in range(8)] for k in K]) #n,8,2,6
sd=np.array([k[0] for k in K]); N=len(K); G=184*N/tried; print(N,tried,G)
def st(bl,k):
  s=A[:,bl,k].sum(1);n=64*len(bl)
  m=s[:,:2]/n; v=(s[:,2:4]-n*m**2)/(n-1); return m[:,0]-m[:,1],v[:,0]-v[:,1]
rng=np.random.default_rng(7); IX=rng.integers(N,size=(10000,N))
def ci(x,f=lambda z:z):
  b=f(x[IX].mean(1)); return '%.4f [%.4f,%.4f]'%(f(x.mean()),*np.percentile(b,[2.5,97.5]))
from itertools import combinations
S8=list(range(8)); sp=[c for c in combinations(S8,4) if 0 in c]; sp=[(list(c),[i for i in S8 if i not in c]) for c in sp]
sp=[p for q in sp for p in (q,q[::-1])]   # 70 ordered splits
P={}
for a,b in sp: P[tuple(a)]=np.array([*st(a,1),*st(a,0)])  # m20 v20 m10 v10
seeds=sorted(set(sd)); fold=np.array([seeds.index(s) for s in sd])
ci2=lambda x:ci(x,lambda z:np.exp(G*z))
def wt(sl): t=np.log(sl)/.54; return t,t*t/2
def pred(x,y,cols,ic=False):
  Z=x[cols].T
  if ic: Z=np.c_[Z,np.ones(N)]
  o=np.zeros(N)
  for f in range(10):
    tr=fold!=f; o[~tr]=Z[~tr]@np.linalg.lstsq(Z[tr],y[tr],rcond=None)[0]
  return o
def gain(a,b,w,rule,base):
  x,y=P[tuple(a)],P[tuple(b)]; Y=w[0]*y[0]+w[1]*y[1]
  def d(r):
    k,c,ic=r
    if k=='raw': return np.sign(w[0]*x[0]+w[1]*x[1])
    if k=='rawmean': return np.sign(x[0])
    if k=='first': return np.ones(N)
    if k=='score': return np.sign(pred(x,Y,c,ic))
    if k=='mean': return np.sign(pred(x,y[0],c,ic))
  return (d(rule)-d(base))/2*Y
R=lambda k,c=None,ic=False:(k,c,ic)
reg=(sp[0]if sp[0][0]==[0,1,2,3] else None)
tests=[('raw vs rawmean',R('raw'),R('rawmean')),
('2pred score vs rawmean',R('score',[0,1]),R('rawmean')),
('4pred score vs 4-info mean(m20,m10)',R('score',[0,1,2,3]),R('mean',[0,2])),
('4pred score vs mean on all 4',R('score',[0,1,2,3]),R('mean',[0,1,2,3])),
('4pred score vs rawmean',R('score',[0,1,2,3]),R('rawmean')),
('mean(m20,m10) vs rawmean',R('mean',[0,2]),R('rawmean')),
('mean(all4) vs rawmean',R('mean',[0,1,2,3]),R('rawmean')),
('score(m20,v10) vs rawmean',R('score',[0,3]),R('rawmean')),
('4pred vs raw rule',R('score',[0,1,2,3]),R('raw')),
('4pred+ic vs mean4+ic',R('score',[0,1,2,3],True),R('mean',[0,1,2,3],True))]
for sl in (2.1,2.9):
  w=wt(sl);print('slope',sl)
  for nm,r,b in tests:
    h=ci2(gain(*reg,w,r,b)); two=ci2((gain(*reg,w,r,b)+gain(*reg[::-1],w,r,b))/2)
    al=ci2(np.mean([gain(a,c,w,r,b) for a,c in sp],0))
    print(f'  {nm:38s} reg-dir {h} | both {two} | 70 splits {al}')
# refit + seed-cluster bootstrap for 4pred vs mean(m20,m10), both directions
print('refit seed-cluster bootstrap')
idx=[np.where(fold==f)[0] for f in range(10)]
for sl in (2.1,2.9):
  w=wt(sl);out=[]
  for _ in range(1500):
    pick=rng.integers(10,size=10);tot=0;n=0
    for a,b in (reg,reg[::-1]):
      x,y=P[tuple(a)],P[tuple(b)];Y=w[0]*y[0]+w[1]*y[1]
      for f in set(pick):
        tr=np.concatenate([idx[g] for g in pick if g!=f]);te=idx[f];c=(pick==f).sum()
        s=np.sign(x[:,te].T@np.linalg.lstsq(x[:,tr].T,Y[tr],rcond=None)[0]);q=np.sign(x[[0,2]][:,te].T@np.linalg.lstsq(x[[0,2]][:,tr].T,y[0][tr],rcond=None)[0])
        tot+=c*((s-q)/2*Y[te]).sum();n+=c*len(te)
    out.append(np.exp(G*tot/n))
  print(sl,np.percentile(out,[2.5,50,97.5]))
for sl in (2.1,2.9):
  g=gain(*reg,wt(sl),R('raw'),R('rawmean'));b=np.exp(G*g[IX].mean(1));print('P(boot raw>1.2)',sl,(b>1.2).mean())

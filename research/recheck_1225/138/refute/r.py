import numpy as np,glob
D='w138/research/rare/'
rd=lambda f,top:(lambda v:{top-len(v)+1+i:x for i,x in enumerate(v)})([float(x) for x in open(f).read().strip().split(',')[5:]])
T=list(range(156,162))
arr=lambda fs,top:np.array([[rd(f,top)[t] for t in T] for f in fs])
Pn=arr(glob.glob(D+'depth/plain/*.txt'),161);Nn=arr(glob.glob(D+'depth/narrow/*.txt'),161)
Po=arr(glob.glob(D+'plain/C/*.txt'),163);No=arr(glob.glob('out138/old/*.txt'),161)
print([x.shape for x in(Pn,Nn,Po,No)])
sets={'new':(Pn,Nn),'old':(Po,No),'pool':(np.vstack([Pn,Po]),np.vstack([Nn,No]))}
i=lambda t:T.index(t)
rng=np.random.default_rng(77);B=20000
def ben(p,n,t,how,d):
  p=np.log(p);n=np.log(n)
  if how=='local up': return d*(p[...,i(t+1)]-p[...,i(t)])
  if how=='plain fit158-161': 
    x=np.array([-1.5,-.5,.5,1.5]);return d*(p[...,i(158):]@x)/5
  if how=='plain fit159-161': return d*(p[...,i(161)]-p[...,i(159)])/2
  if how=='plain secant160-161': return d*(p[...,i(161)]-p[...,i(160)])
  if how=='narrow local down': return d*(n[...,i(t)]-n[...,i(t-1)])
  if how=='narrow fit158-161':
    x=np.array([-1.5,-.5,.5,1.5]);return d*(n[...,i(158):]@x)/5
  if how=='both fit158-160': return d*(p[...,i(160)]-p[...,i(158)]+n[...,i(160)]-n[...,i(158)])/4
def summ(v,s,l=''):
  s=s[np.isfinite(s)];q=np.percentile(s,[2.5,97.5]);return f'{l}{np.exp(v):.2f} [{np.exp(q[0]):.2f},{np.exp(q[1]):.2f}] '
np.seterr(all='ignore')
for k,(P,N) in sets.items():
  p,n=P.mean(0),N.mean(0)
  bp=P[rng.integers(0,len(P),(B,len(P)))].mean(1);bn=N[rng.integers(0,len(N),(B,len(N)))].mean(1)
  d=rng.normal(.856,(1.090-.621)/3.92,B)
  print(k,'P',p,'N',n)
  for t in(158,159,160,161):print('  R',t,summ(np.log(n/p)[i(t)],np.log(bn/bp)[:,i(t)]))
  for h in['local up','plain fit158-161','plain fit159-161','plain secant160-161','narrow local down','narrow fit158-161','both fit158-160']:
    o=f'  {h:20}'
    for t in(158,159,160):
      r=np.log(n/p)[i(t)];rb=np.log(bn/bp)[:,i(t)]
      o+=summ(r-ben(p,n,t,h,.86),rb-ben(bp,bn,t,h,.86),f'| {t}: ')
      if h=='local up' or h=='plain fit158-161': o+=summ(r-ben(p,n,t,h,.86),rb-ben(bp,bn,t,h,d),'d-unc ')
    print(o)
  for t in(159,160,161):
    x=N[:,i(t)];print('  top narrow share',t,round(x.max()/x.sum(),3),'plain',round(P[:,i(t)].max()/P[:,i(t)].sum(),3))
  # delta implied
  print('  implied shift at159,160 using plain fit',np.log(n/p)[i(159)]/ben(p,n,159,'plain fit158-161',1),np.log(n/p)[i(160)]/ben(p,n,160,'plain fit158-161',1))
# coverage: parent=pooled empirical vs lognormal matched
P,N=sets['pool']
for t in(160,161):
  x,y=P[:,i(t)],N[:,i(t)]
  def cov(gx,gy,true,R=1000,b=800):
    c=0
    for _ in range(R):
      X,Y=gx(),gy();s=Y[rng.integers(0,len(Y),(b,len(Y)))].mean(1)/X[rng.integers(0,len(X),(b,len(X)))].mean(1)
      q=np.percentile(s,[2.5,97.5]);c+=q[0]<=true<=q[1]
    return c/R
  print(t,'cov empirical parent',cov(lambda:rng.choice(x,len(x)),lambda:rng.choice(y,len(y)),y.mean()/x.mean()))
  def ln(z):
    a=np.log(z[z>0]);return a.mean(),a.std(ddof=1),(z>0).mean()
  a,b_=ln(x),ln(y);m=lambda q:q[2]*np.exp(q[0]+q[1]**2/2)
  g=lambda q,L:lambda:np.exp(rng.normal(q[0],q[1],L))*(rng.random(L)<q[2])
  print('  lognormal parent sdlog',a[1],b_[1],cov(g(a,len(x)),g(b_,len(y)),m(b_)/m(a)),'model ratio',m(b_)/m(a))
  yy=np.delete(y,y.argmax());print('  without largest narrow R=',yy.mean()/x.mean(), 'max old?',y.max())

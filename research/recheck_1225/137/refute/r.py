import gzip,glob,numpy as np
B='w137/research/beam_loss/';rng=np.random.default_rng(7);k=184/.54
a={};tot=0
for f in glob.glob(B+'results/*.gz'):
  for l in gzip.open(f,'rt'):
    x=l.strip().split(',')
    if x[0]=='S':
      tot+=1
      if x[9]!='-':
        s=list(map(float,x[9:13]));m=(s[0]+s[2])/512;a[x[1],x[2]]=(m,((s[1]+s[3])/512-m*m)/511)
def L(d,w):return {(x[0],x[1]):float(x[4]) for f in glob.glob(B+d+'/*.csv') for x in (l.strip().split(',') for l in open(f)) if x[0]!='E' and x[3]==w}
s8,s24,n64=L('again','1'),L('more','1'),L('again','0');K=sorted(a);assert set(K)==set(s8)==set(s24)
X=np.array([[a[q][0],n64[q],s8[q],s24[q]] for q in K]);nv=np.mean([a[q][1] for q in K]);seed=np.array([q[0] for q in K]);c=k*97/tot
print(tot,len(K),'n16 noise reliability',1-nv/X[:,0].var(ddof=1))
Y=np.c_[X,(8*X[:,2]+24*X[:,3])/32]
def rep(n,d):
  se=d.std(ddof=1)/97**.5;bt=d[rng.integers(0,97,(20000,97))].mean(1)*c
  fl=(np.abs((rng.choice([-1,1],(50000,97))*d).mean(1))>=abs(d.mean())).mean()
  # whole set incl. change-rate error; by seed
  z=np.r_[d,np.zeros(tot-97)];al=np.array([z[rng.integers(0,tot,tot)].mean() for _ in range(4000)])*k
  sm=np.array([d[seed==s].sum() for s in np.unique(seed)])/300*k
  print(n,'%.3f'%(d.mean()*c),'t %.2f'%(d.mean()/se),'boot',np.percentile(bt,[2.5,97.5]).round(2),'all',np.percentile(al,[2.5,97.5]).round(2),'flip p',fl,'seed t7 %.2f'%(sm.mean()/(sm.std(ddof=1)/8**.5)),sm.round(2))
rep('st24-n16',Y[:,3]-Y[:,0]);rep('st32-n16',Y[:,4]-Y[:,0]);rep('n64-n16',Y[:,1]-Y[:,0]);rep('st24',Y[:,3]);rep('st24-n64',Y[:,3]-Y[:,1])
def dis(X):
  C=np.cov(X.T);S=C[2,3];N=(C[2,2]-C[3,3])/(1/8-1/24);A=C[0,0]-nv
  y=(X[:,2]*8+X[:,3]*24)/32;c0=np.cov(X[:,0],y)[0,1];c24=C[0,3]
  S2=C[3,3]-N/24
  return S,S2,c24/np.sqrt(A*S) if S>0 else np.nan,c0/np.sqrt(A*S) if S>0 else np.nan,c24/np.sqrt(A*S2) if S2>0 else np.nan
print('raw',np.corrcoef(X.T).round(2)[0]);print('var24',X[:,3].var(ddof=1),'dis',np.round(dis(X),4))
bb=np.array([dis(X[rng.integers(0,97,97)]) for _ in range(10000)]);print('undefined',np.isnan(bb).mean(0));print(np.nanpercentile(bb,[2.5,50,97.5],axis=0).round(3))
r=[np.corrcoef(X[q][:,0],X[q][:,3])[0,1] for q in rng.integers(0,97,(10000,97))];print('raw CI',np.percentile(r,[2.5,97.5]))
print('MC corr ceiling if true agreement perfect',np.sqrt((1-nv/X[:,0].var(ddof=1))*np.cov(X.T)[2,3]/X[:,3].var(ddof=1)))

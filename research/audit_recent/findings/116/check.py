import glob, os, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); r=np.random.default_rng(7)
def load(p): return np.array([[float(v) for v in open(f).read().split(',')] for f in sorted(glob.glob(f'{H}/{p}'))])
C=load('research/rare/plain/C/*.txt'); D=load('research/rare/plain/D/*.txt'); B=load('research/rare/plain/B/*.txt'); N=load('research/batch/results/tilt-*/?????-0.txt')
get=lambda x,T,t:x[:,5+20-(T-t)]
print('groups',len(B),len(C),len(D),len(N),'seeds C',C[:,0].min(),C[:,0].max(),'N',N[:,0].min(),N[:,0].max())
for n,x,T,ts in(('B',B,175,(175,170,165)),('C',C,163,(163,162,161,160,159)),('D',D,167,(167,165,163,161)),('N',N,161,(161,160,159,158,157))):
  for t in ts:
    v=get(x,T,t); print(n,t,'%.3g ± %.2g share %.0f%% zeros %d median %.2g'%(v.mean(),v.std(ddof=1)/len(v)**.5,100*v.max()/v.sum(),(v==0).sum(),np.median(v)))
a,b,c=get(C,163,161),get(C,163,162),get(N,161,161)
mix=lambda p,q:p**.14*q**.86
def boot(x,k=20000):return r.integers(len(x),size=(k,len(x)))
i=boot(a);j=boot(c);A=a[i].mean(1);BB=b[i].mean(1);CC=c[j].mean(1)
q=lambda v:np.round(np.percentile(v,[2.5,97.5]),2)
print('R',c.mean()/a.mean(),q(CC/A),'S',mix(a.mean(),b.mean())/a.mean(),q(mix(A,BB)/A),'R/S',c.mean()/mix(a.mean(),b.mean()),q(CC/mix(A,BB)))
for t in(160,159):
  x,y=get(C,163,t),get(N,161,t);print(t,y.mean()/x.mean(),q(y[boot(y)].mean(1)/x[boot(x)].mean(1)))
w=N[c.argmax()];print('largest narrow system',w[0],'eff',w[1],w[-6:]);print('exact-N mass of narrow 157..161',np.diff(N[:,-6:].mean(0)))
z=c[c>0];za=a[a>0];print('sorted narrow',np.sort(c));print('sorted plain',np.sort(a))
print('log sd narrow %.2f plain %.2f'%(np.log(z).std(ddof=1),np.log(za).std(ddof=1)))
# coverage of the percentile bootstrap for a true ratio of 1 (shape scenarios, mean 1 each)
def cover(da,dc,name,reps=1500,k=1000):
  lo=hi=0
  for _ in range(reps):
    x,y=da(16),dc(40)
    if x.sum()==0 or y.sum()==0: lo+=1;continue
    Rr=(r.multinomial(40,[1/40]*40,size=k)@y/40)/np.maximum(r.multinomial(16,[1/16]*16,size=k)@x/16,1e-30)
    l,h=np.percentile(Rr,[2.5,97.5]);lo+=l>1;hi+=h<1
  print(f'{name}: lower bound>1 {lo/reps:.1%}, upper<1 {hi/reps:.1%}, coverage {1-(lo+hi)/reps:.1%}')
emp=lambda x:(lambda n:x[r.integers(len(x),size=n)]/x.mean())
def ln(s,p0=0.):return lambda n:np.exp(s*r.standard_normal(n)-s*s/2)*(r.random(n)>=p0)/(1-p0)
cover(emp(a),emp(c),'empirical shapes')
cover(emp(c),emp(c),'plain has narrow shape incl. rare big weight')
cover(ln(np.log(za).std(ddof=1)),ln(np.log(z).std(ddof=1)),'lognormal fits')
for s in(1.,1.5,2.):cover(ln(s),ln(s),f'lognormal sd {s}')
# permutation test of equal distribution, statistic log ratio of means
for t in(161,160,159):
  x,y=get(C,163,t),get(N,161,t);o=y.mean()/x.mean();p=np.r_[x,y];s=np.array([(lambda u:u[16:].mean()/max(u[:16].mean(),1e-30))(r.permutation(p)) for _ in range(20000)])
  print('perm',t,'one-sided p',(s>=o).mean(),'two-sided |log|',(abs(np.log(s+1e-30))>=abs(np.log(o))).mean())
# calibrated lower bound: which bootstrap percentile holds one-sided error at 2.5% under each null shape, and R there
def pstar(da,dc,reps=1500,k=1000):
  u=[]
  for _ in range(reps):
    x,y=da(16),dc(40)
    u.append(np.mean((r.multinomial(40,[1/40]*40,size=k)@y/40)<=(r.multinomial(16,[1/16]*16,size=k)@x/16)))
  return np.percentile(u,2.5)
from scipy.stats import mannwhitneyu
for t in(161,160):
  x,y=get(C,163,t),get(N,161,t);dist=y[boot(y,40000)].mean(1)/np.maximum(x[boot(x,40000)].mean(1),1e-30)
  sd=np.log(y[y>0]).std(ddof=1)
  for nm,da,dc in(('narrow shape in both',emp(y),emp(y)),('lognormal sd %.2f'%sd,ln(sd),ln(sd)),('lognormal sd 1.5',ln(1.5),ln(1.5)),('own shapes',emp(x),emp(y))):
    p=pstar(da,dc);print('calibrated',t,nm,'use percentile %.2f%%, lower bound of R %.2f'%(100*p,np.percentile(dist,100*p)))
  print('observed bootstrap share of R<=1',t,np.mean(dist<=1),'rank test',mannwhitneyu(y,x).pvalue)
  # how often a mean of 16 plain groups misses half when plain has the narrow shape
  m=(emp(y)(16*20000).reshape(-1,16)).mean(1);print('mean of 16 with narrow shape: median %.2f of truth, below .7: %.0f%%'%(np.median(m),100*np.mean(m<.7)))
k=N[:,0]!=71017
for t in(161,160,159):print('without 71017',t,'R %.2f'%(get(N,161,t)[k].mean()/get(C,163,t).mean()))
s1=c.std(ddof=1)/c.mean()
print('relative SE of R: plain narrow-shaped, 16 then 40 groups: %.0f%% %.0f%%'%(100*s1*(1/40+1/16)**.5,100*s1*(1/40+1/40)**.5))

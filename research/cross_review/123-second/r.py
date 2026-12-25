import glob,numpy as np
D='/tmp/claude-0/s/041741265600/scratchpad/review/a122b/d/';g=np.random.default_rng(5)
L=lambda p:np.array([[float(v) for v in open(f).read().split(',')] for f in sorted(glob.glob(D+p))])
C=L('116/research/rare/plain/C/*.txt');N=L('b116/research/batch/results/tilt-*/7*-0.txt')
P=lambda t:C[:,25-(163-t)];Q=lambda t:N[:,25-(161-t)]
NP=np.array([[float(v) for v in open(f).read().split(',')] for f in sorted(glob.glob(D+'138/research/rare/depth/plain/*.txt'))]);NN=np.array([[float(v) for v in open(f).read().split(',')] for f in sorted(glob.glob(D+'138/research/rare/depth/narrow/*.txt'))])
print(C.shape,N.shape,NP.shape,NN.shape)
bs=lambda x,k=20000:x[g.integers(len(x),size=(k,len(x)))].mean(1)
def R(x,y):d=bs(y)/bs(x);return '%.2f [%.2f,%.2f] P(R<=1) %.4f'%(y.mean()/x.mean(),*np.percentile(d,[2.5,97.5]),(d<=1).mean())
for t in(161,160,159):print(t,'old',R(P(t),Q(t)),'| new',R(NP[:,5+t-141],NN[:,5+t-141]),'| new+old',R(np.r_[P(t),NP[:,5+t-141]],np.r_[Q(t),NN[:,5+t-141]]))
x,y=P(161),Q(161);np_,nn=NP[:,25],NN[:,25]
print('max/mean plain old %.1f new %.1f; narrow old %.1f new %.1f; share max narrow %.2f'%(x.max()/x.mean(),np_.max()/np_.mean(),y.max()/y.mean(),nn.max()/nn.mean(),y.max()/y.sum()))
print('w/o 71017',R(x,np.delete(y,y.argmax())))
# type I error of percentile lower>1 at true ratio 1, own implementation
obs=np.sort(bs(y,60000)/bs(x,60000))
def t1(a,b,n,m,rep=1500,k=600):
  u=[]
  for _ in range(rep):
    p,q=a(n),b(m); 
    if p.sum()==0:u.append(0.);continue
    if q.sum()==0:u.append(1.);continue
    u.append((q[g.integers(m,size=(k,m))].mean(1)<=p[g.integers(n,size=(k,n))].mean(1)).mean())
  u=np.array(u);return 'false>1 %.1f%% calib lower %.2f'%(100*(u<.025).mean(),np.quantile(obs,np.quantile(u,.025)))
E=lambda v:(lambda n:g.choice(v/v.mean(),n))
def LN(v):
  w=v[v>0];s=np.log(w).std(ddof=1);z=(v==0).mean();return lambda n:(g.random(n)>=z)/(1-z)*np.exp(s*g.standard_normal(n)-s*s/2)
pl=np.r_[x,np_]
for n,a,b in(('own/own',E(x),E(y)),('own/own plain old+new 40',E(pl),E(y)),('narrow both',E(y),E(y)),('plain both',E(x),E(x)),('LN own',LN(x),LN(y)),('pooled scaled',E(np.r_[x/x.mean(),y/y.mean()]),E(np.r_[x/x.mean(),y/y.mean()]))):print(n,t1(a,b,16,40))

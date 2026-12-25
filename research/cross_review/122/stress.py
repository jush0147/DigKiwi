import sys; sys.path.insert(0,'/tmp/claude-0/s/041741265600/scratchpad/review/a123')
from lib import *
g=np.random.default_rng(5); Y,Z=load(S+'d109/research/leaf',['plain','narrow'])
T0=np.arange(1,3001); a=.05
# same as paper-form formula?
r=(-2*np.log(a)+np.log(-2*np.log(a))+1)/300
print('formula max diff',np.abs(rad(T0)-np.sqrt(2*(T0*r+1)/(T0**2*r)*np.log(np.sqrt(T0*r+1)/a))).max())
def fp(gen,N=3000,B=2000,starts=(5,10,20,50)):
    T=np.arange(1,N+1);R=rad(T);out=np.zeros(len(starts));n=0;up=0
    while n<B:
        k=min(100,B-n); m,s=run(gen(k,N)); n+=k
        for i,x in enumerate(starts): out[i]+=(first(m,s,R,x)<9e9).sum()
    return ' '.join(f'{x}:{o/B:.1%}' for x,o in zip(starts,out))
e=np.random.default_rng(6)
D=Y['narrow']-Y['plain']; D=D-D.mean(); from math import exp
print('raw diff skew',(D**3).mean()/D.std()**3,'kurt',(D**4).mean()/D.std()**4)
print('raw diffs',fp(lambda k,N:D[e.integers(3000,size=(k,N))]))
print('raw diffs to 30000',fp(lambda k,N:D[e.integers(3000,size=(k,N))],30000,1000))
print('t3',fp(lambda k,N:e.standard_t(3,(k,N))))
print('t2.2',fp(lambda k,N:e.standard_t(2.2,(k,N))))
print('exp skew 2',fp(lambda k,N:e.exponential(1,(k,N))-1))
print('lognormal s=1 skew 6',fp(lambda k,N:e.lognormal(0,1,(k,N))-exp(.5)))
for p in (.002,.01): print('tail indicator diff, equal p',p,fp(lambda k,N:(e.random((k,N))<p)*1.-(e.random((k,N))<p)))
def ar(k,N,ph):
    x=e.standard_normal((k,N))
    for i in range(1,N): x[:,i]+=ph*x[:,i-1]
    return x
for ph in(.1,.3): print('AR1',ph,fp(lambda k,N:ar(k,N,ph)))
for c in(.05,.1,.2): print('drift +-',c,'sd, zero total',fp(lambda k,N:e.standard_normal((k,N))+c*np.linspace(1,-1,N)))
d=Y['narrow']-Y['plain'];d=d-d.mean(); print('real seed-order autocorr lags1-5',[round(float((d[l:]*d[:-l]).mean()/d.var()),3) for l in range(1,6)],'corr with index',np.corrcoef(d,T0)[0,1])
# scaling law, Gaussian, no cap
for dl in (.3,.186,.1,.066,.034,.02):
    N=min(int(30/dl**2),60000);R=rad(np.arange(1,N+1));v=np.concatenate([first(*run(e.standard_normal((50,N))+dl),R) for _ in range(20 if N>20000 else 40)])*dl*dl
    print(f'gap/sd {dl}: median {np.median(v):.1f} 90% {np.sort(v)[int(.9*len(v))]:.1f} mean {v[v<9e9].mean():.1f} never {np.mean(v>1e9):.1%}',flush=True)

import numpy as np,os,glob,sys
D='research/rare/depth/'
o={'plain':[],'narrow':[]};stop={}
for l in open(D+'seeds.txt'):
    w,s=l.split()
    f=f'{D}{w}/{s}.txt'
    if os.path.exists(f) and w not in stop: o[w].append([float(x) for x in open(f).read().split(',')[5:]])
    else: stop[w]=1
P=np.array(o['plain']);N=np.array(o['narrow']);print(P.shape,N.shape)
i=lambda t:t-141
for t in (158,159,160,161):
    p,n=P[:,i(t)],N[:,i(t)]
    f=lambda x:(x.mean(),x.std(ddof=1)/len(x)**.5/x.mean(),x.max()/x.sum(),x.sum()**2/(x**2).sum())
    r=n.mean()/p.mean();se=np.hypot(f(n)[1],f(p)[1])
    from math import exp
    print(t,'P %.2e rse%.2f max%.2f ess%.1f'%f(p),'N %.2e rse%.2f max%.2f ess%.1f'%f(n),'R %.2f'%r,'log-delta t~2.1: [%.2f,%.2f]'%(r*exp(-2.1*se),r*exp(2.1*se)))
rng=np.random.default_rng(77);B=100000
bp=P[rng.integers(0,len(P),(B,len(P)))].mean(1);bn=N[rng.integers(0,len(N),(B,len(N)))].mean(1)
q=lambda x:np.round(np.percentile(x,[2.5,50,97.5]),3)
for t in (158,159,160,161):print(t,q(bn[:,i(t)]/bp[:,i(t)]), 'P(R<1)',(bn[:,i(t)]<bp[:,i(t)]).mean())
def T(p,n,a,b):return np.log(n[...,i(a)]/p[...,i(a)]*p[...,i(b)]/n[...,i(b)])
for a,b in((159,160),(159,161),(158,160),(160,161),(158,161)):
    x=T(bp,bn,a,b);print('T',a,b,round(float(T(P.mean(0),N.mean(0),a,b)),3),q(x),'P<0',(x<0).mean())
S=lambda p:(p[...,i(161)]/p[...,i(160)])**.86
x=bn[:,i(160)]/bp[:,i(160)]/S(bp)
print('RS',N[:,i(160)].mean()/P[:,i(160)].mean()/S(P.mean(0)),q(x),S(P.mean(0)))
# shift at 159, 158 as well
for t in (158,159):
    S2=lambda p:(p[...,i(t+1)]/p[...,i(t)])**.86
    print('RS',t,N[:,i(t)].mean()/P[:,i(t)].mean()/S2(P.mean(0)),q(bn[:,i(t)]/bp[:,i(t)]/S2(bp)),S2(P.mean(0)))
# jackknife T
t0=T(P.mean(0),N.mean(0),159,160)
print('drop one narrow T',sorted(round(float(T(P.mean(0),np.delete(N,k,0).mean(0),159,160)),2) for k in range(len(N))))
print('drop one narrow R160',sorted(round(float(np.delete(N,k,0)[:,i(160)].mean()/P[:,i(160)].mean()),2) for k in range(len(N))))

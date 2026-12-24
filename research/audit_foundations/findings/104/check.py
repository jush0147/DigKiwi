import glob,csv,os
import numpy as np
from scipy import stats
R=os.path.dirname(os.path.abspath(__file__))+'/research/'
def load(p):
    d={}
    n=0
    for f in glob.glob(R+p):
        for r in csv.reader(open(f)):
            n+=1; assert r[0] not in d; d[r[0]]=np.array(r[1:],float)
    return d
S1=open(R+'worlds/seeds.txt').read().split(); S2=open(R+'even/seeds.txt').read().split()
print('seeds',len(S1),len(set(S1)),len(S2),len(set(S2)),'overlap',len(set(S1)&set(S2)))
A={k:load(f'worlds/results/games/{k}-*.csv') for k in('1','4','16')}
B={k:load(f'even/results/games/{k}-*.csv') for k in('plain','even','more')}
for k in A: print(k,len(A[k]), set(A[k])==set(S1), set(A[k])==set(S1[:400]))
for k in B: print(k,len(B[k]), set(B[k])==set(S2))
def ci(d): m=d.mean();h=stats.t.ppf(.975,len(d)-1)*d.std(ddof=1)/len(d)**.5; return f'{m:+.3f} [{m-h:+.3f},{m+h:+.3f}] sd{d.std(ddof=1):.2f} n{len(d)}'
L=lambda x:np.c_[x[:,7::2].sum(1),x[:,8::2].sum(1)]
def adj(ms,rng):   # random 10-fold cross fitting, within-seed-pair difference regression AND per arm level regression
    n=len(ms[0]); f=rng.permutation(n)%10; out=[np.empty(n) for _ in ms]; ws=[]
    for h in range(10):
        t=f!=h
        X=np.vstack([L(m[t])-L(m[t]).mean(0) for m in ms]); y=np.hstack([m[t,0]-m[t,0].mean() for m in ms])
        w=np.linalg.lstsq(X,y,rcond=None)[0]; ws.append(w)
        for o,m in zip(out,ms): o[~t]=m[~t,0]-L(m[~t])@w
    return out,np.mean(ws,0)
rng=np.random.default_rng(7)
def rep(D,S,pairs):
    M={k:np.array([D[k][s] for s in S]) for k in D if all(s in D[k] for s in S)}
    ks=list(M); o,w=adj([M[k] for k in ks],rng); F=dict(zip(ks,o))
    print('n',len(S),'w',w)
    for k in ks:
        x=M[k][:,0]; z=L(M[k])
        print(f' {k}: mean {x.mean():.2f} sd {x.std(ddof=1):.2f} min {x.min():.0f} max {x.max():.0f} <=170 {(x<=170).sum()} <=175 {(x<=175).sum()} <=180 {(x<=180).sum()} cpu {M[k][:,6].sum()/x.sum():.3f}; luck mean',z.mean(0).round(3),'se',(z.std(0)/len(z)**.5).round(3),'skipped',M[k][:,5].mean().round(2))
    for a,b in pairs:
        d=M[a][:,0]-M[b][:,0]
        print(f' {a}-{b} raw',ci(d),'| adj',ci(F[a]-F[b]),'| luck part',ci((L(M[a])-L(M[b]))@w),'| same',(d==0).mean().round(3), 'identical luck', (np.abs(M[a][:,7:]-M[b][:,7:]).sum(1)<.02).mean().round(3))
        zd=L(M[a])-L(M[b]); print('   signtest better/worse',(d<0).sum(),(d>0).sum())
        h=np.arange(len(d)); print('   halves',ci(d[h%2==0]),ci(d[h%2==1]), '| before last 20 rows',ci(M[a][:,1]-M[b][:,1]))
    return M,F
print('== #104'); M1,F1=rep({k:A[k] for k in('1','4')},S1,[('4','1')])
print('== #104 first 400'); rep(A,S1[:400],[('4','1'),('16','1'),('16','4')])
print('== #107'); M2,F2=rep(B,S2,[('even','plain'),('more','even'),('more','plain')])
p=np.r_[M1['1'][:,0],M2['plain'][:,0]]; m=np.r_[M1['4'][:,0],M2['more'][:,0]]
print('== pooled',ci(m-p),'adj',ci(np.r_[F1['4']-F1['1'],F2['more']-F2['plain']]))
idx=rng.integers(5000,size=(10000,5000)); 
r=m[idx].std(1)/p[idx].std(1); print(' sd ratio',(m.std()/p.std()).round(3),np.percentile(r,[2.5,97.5]).round(3))
for t in(170,175,180):
    a,b=p<=t,m<=t; q=b[idx].sum(1)/np.maximum(a[idx].sum(1),1)
    print(' <=',t,a.sum(),b.sum(),(b.sum()/a.sum()).round(2),np.percentile(q,[2.5,97.5]).round(2),'McNemar p',stats.binomtest(int((b&~a).sum()),int((a^b).sum())).pvalue)
a,b=M1['1'][:,0]<=175,M1['4'][:,0]<=175; print(' #104 <=175 diff',ci(b*1.-a))
# share of the 48 vs 12 gain bias could explain, bias benefit / total, bootstrapped jointly
for nm,X in(('raw',{k:M2[k][:,0] for k in M2}),('adj',F2)):
    e=X['even']-X['plain'];g=X['more']-X['plain']; i=rng.integers(4000,size=(10000,4000)); q=e[i].mean(1)/g[i].mean(1)
    print(' bias share',nm,(e.mean()/g.mean()).round(3),np.percentile(q,[2.5,97.5]).round(3))
# effective sample size cost of weighting
for K in(7,5,6,3):
  for W in(12,28,48,112):
    c=np.array([W//K+(i<W%K) for i in range(K)]);w=np.repeat(1/c,c); ess=w.sum()**2/(w**2).sum(); print(' kinds',K,'worlds',W,'counts',c.min(),c.max(),'ESS',ess.round(2),end=';')
print()
t=[np.loadtxt(R+f'worlds/results/time/ws{k}.txt') for k in(1,4,16)]
for x in t: print(' time',len(x),np.median(x[:,1]).round(3),np.percentile(x[:,1],95).round(3),x[:,1].max(),(x[:,1]>.25).mean().round(3))

import numpy as np, glob, os
from scipy import stats
D=os.path.dirname(os.path.abspath(__file__))+'/research/leaf/'
seeds=open(D+'seeds.txt').read().split(); assert len(set(seeds))==3000
A={}
for k in('plain','narrow','residual','more'):
    d={}
    for f in glob.glob(D+f'results/{k}-*.csv'):
        for l in open(f):
            r=l.strip().split(','); assert r[0] not in d; d[r[0]]=[float(v) for v in r[1:]]
    assert set(d)==set(seeds); A[k]=np.array([d[s] for s in seeds])
N={k:v[:,0] for k,v in A.items()}
def ci(d,q): 
    s=d.std(ddof=1)/len(d)**.5; c=stats.norm.ppf(.5+q/200); return f'{d.mean():+.3f} [{d.mean()-c*s:+.3f},{d.mean()+c*s:+.3f}] z={d.mean()/s:+.1f}'
print('== arms')
for k in N: print(k,N[k].mean().round(3),N[k].std(ddof=1).round(2),N[k].min(),(N[k]<=170).sum(),(N[k]<=175).sum(),'cpu',(A[k][:,1].sum()/N[k].sum()).round(3),'skipped/game',A[k][:,2].mean().round(2),A[k][:,2].max())
Z={k:np.c_[A[k][:,3::2].sum(1),A[k][:,4::2].sum(1)] for k in A}
print('== luck mean (se) per arm, sd, corr with locks')
for k in Z:
    m=Z[k].mean(0);se=Z[k].std(0,ddof=1)/3000**.5
    print(k,m.round(3),se.round(3),'z',(m/se).round(2),'sd',Z[k].std(0).round(2),'corr',[round(np.corrcoef(Z[k][:,j],N[k])[0,1],3) for j in(0,1)])
print('== per-slot luck means z');
for k in A: print(k,(A[k][:,3:].mean(0)/(A[k][:,3:].std(0,ddof=1)/3000**.5)).round(1))
def beta(Zs,ys): return np.linalg.lstsq(np.vstack([z-z.mean(0) for z in Zs]),np.hstack([y-y.mean() for y in ys]),rcond=None)[0]
allk=list(N); half=np.arange(3000)%2
def cross(armsfit,center=False,perarm=False,half=half,nf=2):
    F={k:np.empty(3000) for k in N}
    for h in range(nf):
        t=half!=h
        for k in N:
            use=[k] if perarm else armsfit
            w=beta([Z[j][t] for j in use],[N[j][t] for j in use])
            z=Z[k]-(Z[k].mean(0) if center else 0)
            F[k][~t]=N[k][~t]-z[~t]@w
    return F
P=[('narrow','plain',97.5),('residual','plain',97.5),('narrow','more',95),('more','plain',95),('residual','more',95)]
def out(name,F):
    print('==',name)
    for a,b,q in P: print('  ',a,'-',b,ci(F[a]-F[b],q))
out('raw',N); C=cross(allk); out('pooled crossfit (frozen)',C)
print('luck contribution raw-adj',{f'{a}-{b}':round((N[a]-N[b]-C[a]+C[b]).mean(),3) for a,b,_ in P})
out('per-arm coefficients',cross(None,perarm=True))
out('centred luck (removes mean imbalance) = same as raw mean',cross(allk,center=True))
print('coef by arm',{k:beta([Z[k]],[N[k]]).round(3).tolist() for k in N},'pooled',beta([Z[k] for k in N],[N[k] for k in N]).round(3))
print('== paired-difference regression with luck difference (z diff mean zero assumed), HC-robust via bootstrap')
rng=np.random.default_rng(7)
for a,b,q in P:
    d=N[a]-N[b];dz=Z[a]-Z[b];
    def f(i):
        X=np.c_[np.ones(len(i)),dz[i]];return np.linalg.lstsq(X,d[i],rcond=None)[0]
    B=np.array([f(rng.integers(3000,size=3000))[0] for _ in range(1000)])
    print('  ',a,b,f(np.arange(3000)).round(3),np.percentile(B,[50-q/2,50+q/2]).round(3))
print('== 200 random half-splits: spread of adjusted estimate')
R=[]
for _ in range(200):
    F=cross(allk,half=rng.permutation(half)); R.append([(F[a]-F[b]).mean() for a,b,_ in P])
print(np.mean(R,0).round(3),np.std(R,0).round(4))
print('== refit-inside bootstrap (frozen estimator)')
R=[]
N0,Z0=dict(N),dict(Z)
for _ in range(1000):
    i=rng.integers(3000,size=3000)
    for k in N0:N[k]=N0[k][i];Z[k]=Z0[k][i]
    # keep duplicates in the same half
    F=cross(allk,half=half[i]); R.append([(F[a]-F[b]).mean() for a,b,_ in P])
N.update(N0);Z.update(Z0)
for (a,b,q),r in zip(P,np.array(R).T): print('  ',a,b,np.percentile(r,[50-q/2,50+q/2]).round(3))
print('== null: swap labels of the pair at random, false positives in 2000 (narrow/plain, frozen two-arm)')
d=C['narrow']-C['plain']; e=d-d.mean(); z=[]
s=rng.choice([-1,1],size=(2000,3000)); m=(s*e).mean(1)/(e.std()/3000**.5); print((abs(m)>2.2414).mean())
print('== tails paired McNemar')
for t in(170,175):
    for a,b,_ in P:
        x=(N[a]<=t);y=(N[b]<=t);n1=(x&~y).sum();n2=(y&~x).sum();print(t,a,b,n1,n2,'p',round(stats.binomtest(int(n1),int(n1+n2)).pvalue,3))
print('== more-plain and halves stability'); 
for h in(0,1): print(h,[(round((C[a]-C[b])[half==h].mean(),3)) for a,b,_ in P])
print('== joint mean-zero tests of luck (Hotelling)')
def hot(M): n,p=M.shape; m=M.mean(0); t=n*m@np.linalg.solve(np.cov(M.T),m); return round(float(stats.f.sf(t*(n-p)/(p*(n-1)),p,n-p)),3)
print('totals, 4 arms x 2',hot(np.hstack([Z[k] for k in N])))
for k in N: print(k,'12 slots',hot(A[k][:,3:]))
print('all 48',hot(np.hstack([A[k][:,3:] for k in N])))
for a,b,_ in P: print('luck difference',a,b,((Z[a]-Z[b]).mean(0)/((Z[a]-Z[b]).std(0,ddof=1)/3000**.5)).round(2),'p',hot(Z[a]-Z[b]))
print('== replication data of #113 (58e545d0)')
Q=os.path.dirname(os.path.abspath(__file__))+'/research/dense_leaf/results/'
B={}
for k in('plain','narrow'):
    d={}
    for f in glob.glob(Q+f'{k}-*.csv'):
        for l in open(f):
            r=l.strip().split(','); d[r[0]]=[float(v) for v in r[1:]]
    B[k]=d
ss=sorted(set(B['plain'])&set(B['narrow'])); print(len(ss),'seeds, overlap',len(set(ss)&set(seeds)))
B={k:np.array([v[s] for s in ss]) for k,v in B.items()}
zz={k:np.c_[v[:,3::2].sum(1),v[:,4::2].sum(1)] for k,v in B.items()}
w=beta([Z[k] for k in N],[N[k] for k in N])  # coefficients entirely from #109
d=B['narrow'][:,0]-B['plain'][:,0]; print('raw',ci(d,97.5),'adj',ci(d-(zz['narrow']-zz['plain'])@w,97.5))
for k in B: print(k,'12-slot mean-zero p',hot(B[k][:,3:]),'slot z',(B[k][:,3:].mean(0)/(B[k][:,3:].std(0,ddof=1)/len(ss)**.5)).round(1))

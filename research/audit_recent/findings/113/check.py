"""Independent recomputation for #113. Usage: python3 -I check.py research/dense_leaf"""
import csv,sys,pathlib,numpy as np
from scipy import stats
D=pathlib.Path(sys.argv[1]); seeds=[int(s) for s in (D/'seeds.txt').read_text().split()]
assert len(set(seeds))==3000
A={}; chunk={}
for k in('plain','narrow','dense'):
    d={}
    for i in range(20):
        for r in csv.reader(open(D/f'results/{k}-{i}.csv')):
            assert int(r[0]) not in d; d[int(r[0])]=[float(v) for v in r[1:]]; chunk[int(r[0])]=i
    assert set(d)==set(seeds); A[k]=np.array([d[s] for s in seeds])
    n=A[k][:,0]; print(k,n.mean().round(4),n.std(ddof=1).round(4),n.min(),[(n<=t).sum() for t in(165,170,175,180)],n.max(),'cpu/lock',(A[k][:,1].sum()/n.sum()).round(3))
ch=np.array([chunk[s] for s in seeds])
def ci(d): 
    m,s=d.mean(),d.std(ddof=1)/len(d)**.5; return f'{m:+.4f} se {s:.4f} [{m-1.96*s:+.3f},{m+1.96*s:+.3f}] t={m/s:.2f}'
Z={k:np.c_[v[:,3::2].sum(1),v[:,4::2].sum(1)] for k,v in A.items()}
print('columns',A['dense'].shape,'third column mean (override?)',{k:v[:,2].mean() for k,v in A.items()})
print('--- mean of luck terms (must be 0)')
for k in A:
    for j,nm in enumerate(('odd','even')): print(k,nm,ci(Z[k][:,j]))
    print('  bins',[f'{A[k][:,c].mean()/(A[k][:,c].std()/3000**.5):+.1f}' for c in range(3,15)])
for a,b in(('dense','narrow'),('dense','plain'),('narrow','plain')):
    print('---',a,b); d=A[a][:,0]-A[b][:,0]; print('raw      ',ci(d)); print('  wilcoxon p',stats.wilcoxon(d).pvalue, 'cluster by job t',stats.ttest_1samp([d[ch==i].mean() for i in range(20)],0))
    dz=Z[a]-Z[b]
    for j in(0,1): print('  dz',j,ci(dz[:,j]))
    # cross-fit pooled (authors' idea), own implementation: random halves, many splits
    out=[];rng=np.random.default_rng(1)
    for rep in range(50):
        h=rng.permutation(3000)%2; f={k:np.empty(3000) for k in A}
        for g in(0,1):
            t=h!=g; X=np.vstack([Z[k][t]-Z[k][t].mean(0) for k in A]); y=np.hstack([A[k][t,0]-A[k][t,0].mean() for k in A])
            w=np.linalg.solve(X.T@X,X.T@y)
            for k in A: f[k][~t]=A[k][~t,0]-Z[k][~t]@w
        out.append((f[a]-f[b]).mean())
    print('pooled 50 splits',np.mean(out).round(4),np.std(out).round(4),ci(f[a]-f[b]),'w',w)
    print('coef 1 (no fit)',ci(d-dz.sum(1)), ' coef -1',ci(d+dz.sum(1)))
    X=np.c_[np.ones(3000),dz]; w,*_=np.linalg.lstsq(X,d,rcond=None); r=d-X@w; print('own-pair regression',w.round(4),'se',(r.std(ddof=3)*np.sqrt(np.linalg.inv(X.T@X)[0,0])).round(4))
    X=np.c_[np.ones(3000),A[a][:,3:],A[b][:,3:]]; w,*_=np.linalg.lstsq(X,d,rcond=None); r=d-X@w; print('24 luck columns',w[0].round(4),'se',(r.std(ddof=25)*np.sqrt(np.linalg.inv(X.T@X)[0,0])).round(4))
    # per-arm coefficients
    g=d.copy()
    for k,s in((a,1),(b,-1)):
        X=np.c_[np.ones(3000),Z[k]]; w,*_=np.linalg.lstsq(X,A[k][:,0],rcond=None); g=g-s*Z[k]@w[1:]; print('  own coef',k,w.round(3))
    print('per-arm coef',ci(g))
    e=np.arange(3000)<1500; print('halves raw',d[e].mean().round(3),d[~e].mean().round(3))
for t in(165,170,175,180):
    for a,b in(('dense','narrow'),('dense','plain')):
        x,y=A[a][:,0]<=t,A[b][:,0]<=t; p,q=(x&~y).sum(),(~x&y).sum(); print('tail',t,a,b,p,q,'McNemar p',round(stats.binomtest(int(p),int(p+q)).pvalue,3) if p+q else None)

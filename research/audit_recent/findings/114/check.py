import csv,glob,os,numpy as np
from scipy import stats
os.chdir(os.path.dirname(os.path.abspath(__file__)))
D='research/rare/tilt/'
rd=lambda f:{int(r[0]):r[1:] for r in csv.reader(open(f))}
T={k:rd(D+f'tail-{k}.csv') for k in (0,1,2,4)}; M={k:rd(D+f'mean-{k}.csv') for k in (0,1,2,4)}
# raw batch files identical?
bad=n=0
for f in glob.glob('batch/research/batch/results/tilt-*/71*.txt'):
    s,k=os.path.basename(f)[:-4].split('-'); r=open(f).read().strip().split(','); n+=1; bad+= r[1:]!=T[int(k)][int(s)]
print('tail raw files',n,'mismatch',bad)
for k,g in((0,'dev-base-*'),(1,'mean-1-*'),(2,'mean-2-*'),(4,'mean-4-*')):
    r={}
    for f in glob.glob(f'batch/research/batch/results/{g}/games.csv'): r.update(rd(f))
    print('mean',k,len(r),'mismatch',sum(r.get(s)!=M[k][s] for s in M[k]))
S=sorted(T[0]); q={k:np.array([[float(v) for v in T[k][s][4:]] for s in S]) for k in T}
assert all(sorted(T[k])==S for k in T) and len(S)==40
rng=np.random.default_rng(7); I=rng.integers(40,size=(40000,40)); J=rng.integers(40,size=(40000,40))
def jack(x,y,paired=False,c=.95):
    # delta on log scale, t quantile
    a=x/x.mean()-1; b=y/y.mean()-1
    se=np.sqrt((a.var(ddof=1)+b.var(ddof=1))/40) if not paired else (a-b).std(ddof=1)/40**.5
    t=stats.t.ppf((1+c)/2,39); l=np.log(x.mean()/y.mean()); return np.exp([l-t*se,l+t*se])
for t in range(157,162):
    i=t-141; b=q[0][:,i]; print(f'<= {t}: base {b.mean():.3g} se {b.std(ddof=1)/40**.5:.2g} share {b.max()/b.sum():.0%} nonzero {(b>0).sum()}')
    for k in(1,2,4):
        x=q[k][:,i]; r=x[I].mean(1)/b[J].mean(1); p=x[I].mean(1)/b[I].mean(1)
        f=lambda v:np.round(v,2)
        print(f'  θ{k} p {x.mean():.3g} se {x.std(ddof=1)/40**.5:.2g} share {x.max()/x.sum():.0%} ratio {x.mean()/b.mean():.2f} ind95 {f(np.percentile(r,[2.5,97.5]))} ind98.3 {f(np.percentile(r,[.8333,99.1667]))} pair95 {f(np.percentile(p,[2.5,97.5]))} pair98.3 {f(np.percentile(p,[.8333,99.1667]))} delta98.3 {f(jack(x,b,c=1-.05/3))} corr {np.corrcoef(x,b)[0,1]:.2f}; Mann-Whitney p {stats.mannwhitneyu(x,b).pvalue:.3f} Wilcoxon {stats.wilcoxon(x,b).pvalue:.3f}')
g={k:np.array([float(M[k][s][0]) for s in sorted(M[0])]) for k in M}
for k in g:
    d=g[k]-g[0]; se=d.std(ddof=1)/len(d)**.5; print('mean',k,len(d),g[k].mean().round(3),'max',g[k].max(),'d %.3f [%.3f,%.3f]'%(d.mean(),d.mean()-1.96*se,d.mean()+1.96*se),'sd',g[k].std(ddof=1).round(2),'<=170',(g[k]<=170).sum(),'<=172',(g[k]<=172).sum(),'<=175',(g[k]<=175).sum())
# drop the dominant base system; leave-one-out range
b=q[0][:,20]; j=b.argmax()
for k in(1,2,4):
    x=q[k][:,20]; L=[np.delete(x,a).mean()/np.delete(b,c).mean() for a in range(40) for c in range(40)]
    print('θ',k,'without largest base system',round(x.mean()/np.delete(b,j).mean(),2),'leave-one-out',round(min(L),2),round(max(L),2))
    r=x[I].mean(1)/np.delete(b,j)[rng.integers(39,size=(40000,39))].mean(1); print('    98.3%',np.percentile(r,[.8333,99.1667]).round(2))
# coverage of the bootstrap ratio interval under a skewed law fitted to the base (lognormal of matched log sd)
for name,z in(('lognormal fitted to θ0',np.log(b[b>0]).std(ddof=1)),('heavier: cv matched',np.sqrt(np.log(1+(b.std(ddof=1)/b.mean())**2)))):
    c95=c983=hi=0;R=1500
    for _ in range(R):
        x=np.exp(rng.normal(0,z,40)); y=np.exp(rng.normal(0,z,40)); r=x[I[:2000]].mean(1)/y[J[:2000]].mean(1)
        lo,up=np.percentile(r,[.8333,99.1667]); c983+=lo<=1<=up; lo,up=np.percentile(r,[2.5,97.5]); c95+=lo<=1<=up
    print(name,'sigma %.2f'%z,'coverage 98.3%%: %.3f, 95%%: %.3f'%(c983/R,c95/R))
# exchange rate 2.1/lock
for k in(1,2,4): d=(g[k]-g[0]).mean(); print('θ',k,'predicted from mean at 2.1x per lock',round(2.1**-d,2))
print('slope implied by base tail 157..161',(q[0].mean(0)[17:]/q[0].mean(0)[16:-1]).round(2))

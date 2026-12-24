import csv,random,collections
import numpy as np
B='WORK/audit/110/research/v3_fast_narrow/'
R=list(csv.DictReader(open(B+'blind_32.csv')))
S=[int(x) for x in open(B+'blind_seeds_32.txt') if x.strip()]
A=['narrow_f32','narrow_bag_grp','narrow_p1000']
T={a:{int(r['seed']):r for r in R if r['arm']==a} for a in A}
print(len(R),len(set(S)),all(set(T[a])==set(S) for a in A),collections.Counter(r['status'] for r in R))
g=lambda a,k:np.array([float(T[a][s][k]) for s in S])
for a in A:
    p,t=g(a,'pieces'),g(a,'total_ms')
    print(a,'mean',p.mean(),'sd',p.std(ddof=1).round(3),'ms/lock',(t.sum()/p.sum()).round(3),'p99',g(a,'p99_ms').mean().round(2),'max',g(a,'max_ms').max(),'>250',g(a,'over_250').sum(),p.sum(),'games p99>250',(g(a,'p99_ms')>250).sum(),'games any>250',(g(a,'over_250')>0).sum())
print('sum decision minutes',sum(float(r['total_ms']) for r in R)/6e4)
rng=np.random.default_rng(1); I=rng.integers(0,32,(20000,32))
ci=lambda v:np.percentile(v[I].mean(1),[2.5,97.5]).round(3)
from scipy import stats
for a,b in [(1,0),(2,1),(2,0)]:
    x,y=A[a],A[b]; d=g(x,'pieces')-g(y,'pieces'); m=g(x,'total_ms')-g(y,'total_ms'); pc=100*m/g(y,'total_ms')
    lp=100*(g(x,'mean_lock_ms')/g(y,'mean_lock_ms')-1)
    tot=100*(g(x,'total_ms')[I].sum(1)/g(y,'total_ms')[I].sum(1)-1)
    se=d.std(ddof=1)/32**.5
    print(x,'vs',y,'faster',(m<0).sum(),'pct',pc.mean().round(3),ci(pc),'ms',m.mean().round(1),ci(m),'per-lock pct',lp.mean().round(3),'ratio of sums',(100*(g(x,'total_ms').sum()/g(y,'total_ms').sum()-1)).round(3),np.percentile(tot,[2.5,97.5]).round(2),'same',(d==0).sum(),'dP',d.mean(),ci(d),'t CI',(d.mean()+np.array([-1,1])*stats.t.ppf(.975,31)*se).round(3),'se',se.round(3),'diffs',d[d!=0])
# is timing concentrated by position (idx%3)?
for i in range(3):
    print('rot',i,[round(g(a,'mean_lock_ms')[i::3].mean(),1) for a in A])
# chance that two unrelated games have equal piece totals
p=g(A[1],'pieces'); print('P(equal totals, unrelated)',np.mean([p[i]==p[j] for i in range(32) for j in range(32) if i!=j]).round(3))

import numpy as np,collections
r=np.random.default_rng(4); B=collections.defaultdict(list)
for l in open('data/slips.csv'):
    v=l.strip().split(',')
    if len(v)==20: B[int(v[0]),int(v[1])].append([float(x) for x in v[3:]])
S=sorted(B); rate=.53202; out=[]
for k in S:
    x=np.array(B[k])[:,2::2]          # rows gained per block of futures, all locks played
    if x.shape[0]==1: out.append((0,0,0,0,0)); continue
    x=x-x[0]; n=x.shape[1]; full=x.mean(1).max()
    H=[];C=[];L=[]
    from itertools import combinations
    for c in combinations(range(n),n//2):
        a=x[:,c].mean(1); o=[i for i in range(n) if i not in c]; j=a.argmax(); H.append(a[j]); C.append(x[j,o].mean())
    for i in range(n):
        o=[q for q in range(n) if q!=i]; j=x[:,o].mean(1).argmax(); L.append(x[j,i])
    h,cr=np.mean(H),np.mean(C); out.append((full,h,cr,np.mean(L),(h+cr)/2))
o=np.array(out)/rate*100; sd=np.array([k[0] for k in S]); u,at=np.unique(sd,return_inverse=True); n=np.bincount(at); W=r.integers(0,len(u),(4000,len(u)))
def say(t,v):
    s=np.bincount(at,v); q=s[W].sum(1)/n[W].sum(1); lo,hi=np.percentile(q,[2.5,97.5]); print(f'{t:42} {v.mean():.2f}% [{lo:.2f}, {hi:.2f}] -> 100L {185.36/(1+v.mean()/100):.2f} [{185.36/(1+hi/100):.2f}, {185.36/(1+lo/100):.2f}]')
print(len(S),'boards',len(u),'seeds')
say('best of all (too high)',o[:,0]); say('chosen on 7/8, priced on 1/8 (too low)',o[:,3]); say('half + cross (their estimate)',o[:,4]); say('Richardson 2U(n)-U(n/2)',2*o[:,0]-o[:,1])

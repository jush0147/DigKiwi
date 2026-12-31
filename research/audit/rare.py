import numpy as np,gzip
r=np.random.default_rng(3)
def load(f):
    G={}
    for l in (gzip.open(f,'rt') if f.endswith('gz') else open(f)):
        v=l.strip().split(',')
        if len(v)>10: G.setdefault(v[0],{})[v[1].split(':')[0]]=v
    return G
for f,top in (('data/tail156.csv',156),('data/soft.csv.gz',156),('data/near.csv.gz',165)):
    G=load(f); names=[n for n in ('plain','price','soft') if any(n in g for g in G.values())]
    P={n:np.array([[float(x) for x in g[n][11:]] if n in g else [0]*13 for g in G.values()]) for n in names}
    W=r.integers(0,len(G),(20000,len(G))); print(f,len(G),'groups',names,'missing',sum(any(n not in g for n in names) for g in G.values()))
    a,b=P[names[0]],P[names[1]]
    for k in range(12,6,-1):
        x,y=a[:,k],b[:,k]
        if x.mean()==0 or y.mean()==0: break
        q=y[W].mean(1)/np.maximum(x[W].mean(1),1e-300); se=x.std(ddof=1)/len(x)**.5
        o=np.argsort(y)[::-1][3:]
        print(f'  <={top-12+k}: plain {x.mean():.3e} +-{se/x.mean():.0%} other {y.mean():.3e}  x{y.mean()/x.mean():.2f} [{np.percentile(q,2.5):.2f},{np.percentile(q,97.5):.2f}] without its best 3 x{y[o].mean()/x.mean():.2f}; plain step to one fewer x{(a[:,k].mean()/a[:,k-1].mean() if a[:,k-1].mean() else 0):.2f}')

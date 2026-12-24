# Same weighting scheme as rare.rs on a toy chain with a known answer: is the estimate unbiased with a WRONG judge?
# 12 steps, each reveals hole class (i.i.d.) and a piece from a 7-bag; the "cost" of a step depends on both. P(total <= target).
import numpy as np
from functools import lru_cache
rng=np.random.default_rng(3); STEPS=14; TGT=17; G=(0,0,1,1,2); PC=(0,0,1,1,1,2,2)
@lru_cache(None)
def P(n,left,bag):
    if left<0: return 0.
    if n==STEPS: return 1.
    b=[i for i in range(7) if bag>>i&1]; s=0.
    for i in b:
        nb=bag^1<<i or 127
        for g in G: s+=P(n+1,left-PC[i]-g,nb)
    return s/len(b)/len(G)
def hope(n,left): return np.exp(.35*left-.25*(STEPS-n)) if left>=0 else 0.   # deliberately wrong
def run(size=16):
    w=np.ones(size); st=[(TGT,127)]*size; h=[hope(0,TGT)]*size; w*=h[0]; norm=1.
    for n in range(STEPS):
        for k in range(size):
            if w[k]==0: continue
            left,bag=st[k]; b=[i for i in range(7) if bag>>i&1]; opts=[]
            for g in rng.integers(5,size=8):
                for i in b: opts.append((left-PC[i]-G[g],bag^1<<i or 127))
            H=np.array([hope(n+1,o[0]) for o in opts]); m=H.mean()
            if m==0: w[k]=0; continue
            j=rng.choice(len(H),p=H/H.sum()); w[k]*=m/h[k]; h[k]=H[j]; st[k]=opts[j]
        s=w.sum()
        if s==0: return 0.
        if s*s/(w*w).sum()<size/2:
            norm*=s/size; u=rng.random(); idx=np.minimum(np.searchsorted(np.cumsum(w)/s*size+u,np.arange(1,size+1),side='left'),size-1)
            st=[st[i] for i in idx]; h=[h[i] for i in idx]; w=np.ones(size)
    return norm*sum(w[k]/h[k] for k in range(size) if w[k]>0)/size
x=np.array([run() for _ in range(6000)]); print('exact %.4e  estimate %.4e ± %.1e'%(P(0,TGT,127),x.mean(),x.std()/len(x)**.5))

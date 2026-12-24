"""cross.py  Splits results/cross.csv into the pieces, the holes and how they match."""
import numpy as np
d={}
for f in ['research/atlas/results/cross.csv']:
    for l in list(open(f))[1:]: a,b,c=l.split(','); d[int(a),int(b)]=int(c)
P=sorted({a for a,b in d}); H=sorted({b for a,b in d}); print(len(d),'of',len(P)*len(H))
if len(d)==196:
    M=np.array([[d[a,b] for b in H] for a in P],float); n=len(P)
    def parts(M):
        a,b=M.shape; g=M.mean(); r=M.mean(1)-g; c=M.mean(0)-g; e=M-g-r[:,None]-c[None]; me=(e**2).sum()/((a-1)*(b-1)); return (b*(r**2).sum()/(a-1)-me)/b,(a*(c**2).sum()/(b-1)-me)/a,me
    p,h,e=parts(M); t=p+h+e; print('mean %.2f, min %d'%(M.mean(),M.min())); print('variance: pieces %.2f (%.0f%%), holes %.2f (%.0f%%), the match and search noise %.2f (%.0f%%)'%(p,100*p/t,h,100*h/t,e,100*e/t))
    rng=np.random.default_rng(1); s=[]
    for _ in range(4000):
        p,h,e=parts(M[rng.integers(0,n,n)][:,rng.integers(0,n,n)]); s.append((p/(p+h+e),h/(p+h+e),h-p))
    print('shares, 95%',np.percentile(s,(2.5,97.5),axis=0).round(2).tolist()); print('row means',np.sort(M.mean(1)).round(1),'\ncolumn means',np.sort(M.mean(0)).round(1))

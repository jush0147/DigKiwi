"""cmp.py REF NEW: gaps to the first lock per future; NEW against REF on the same futures"""
import sys,numpy as np
def rd(p): return {tuple(l.split('\t')[:2]):[np.array(x.split(','),float) for x in l.rstrip('\n').split('\t')[2:]] for l in open(p)}
A=rd(sys.argv[1])
for p in sys.argv[2:]:
    B=rd(p); a=[];b=[];m=[]
    for k in B:
        if k not in A or len(B[k])<2: continue
        for j in range(1,len(B[k])):
            n=min(len(A[k][0]),len(B[k][0])); x=(A[k][j]-A[k][0])[:n]; y=(B[k][j]-B[k][0])[:n]
            if abs(x.mean())>2: continue
            a.append(x);b.append(y)
    a=np.array(a);b=np.array(b);n=a.shape[1];d=b-a; within=d.var(1,ddof=1).mean(); bias=max(d.mean(1).var(ddof=1)-within/n,0)**.5
    print(f'{p:28} {len(a)} locks x {n}: noise of a future ref {a.var(1,ddof=1).mean()**.5:.3f} new {b.var(1,ddof=1).mean()**.5:.3f}, corr {np.corrcoef((a-a.mean(1)[:,None]).ravel(),(b-b.mean(1)[:,None]).ravel())[0,1]:.3f}; shift {d.mean():+.3f}, lasting difference {bias:.3f} (gap itself {a.mean(1).std():.3f})')

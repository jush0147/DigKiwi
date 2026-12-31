"""tail.py GAMES12.gz GAMES48.gz   Good games under the usual and the even futures: counts at every threshold, and how often swapping the two results of a pair at random gives a shortfall as large at ANY of these thresholds."""
import sys,gzip,numpy as np
R=np.random.default_rng(7); T=np.arange(166,181); D={}
for n,f in zip(('12 futures','48 with the net'),sys.argv[1:]): D[n]=np.array([list(map(int,l.split()))[1:] for l in gzip.open(f,'rt')])
D['both']=np.concatenate(list(D.values()))
for n,A in D.items():
    a,b=[(A[:,[i]]<=T).astype(np.int32) for i in (0,1)]; d=b-a; v=np.sqrt((d**2).sum(0)); v[v==0]=1; z=d.sum(0)/v
    keep=(d!=0).any(1); d=d[keep]; N=4000; m=np.empty(N); one=np.empty(N); i=int(np.where(T==170)[0][0])
    for k in range(N): s=R.choice([-1,1],len(d))@d/v; m[k]=s.min(); one[k]=s[i]
    print(n,len(A),'pairs; spread of a game',A.std(0,ddof=1).round(3),'; correlation in a pair',np.corrcoef(A.T)[0,1].round(2))
    print('  at most  ',*[f'{t:5}' for t in T]); print('  usual    ',*[f'{x:5}' for x in a.sum(0)]); print('  even     ',*[f'{x:5}' for x in b.sum(0)]); print('  z        ',*[f'{x:5.1f}' for x in z])
    print(f'  shortfall at 170 alone: {(one<=z[i]+1e-9).mean():.3f} by chance (one side); lowest z at any threshold {z.min():.2f}: {(m<=z.min()+1e-9).mean():.3f} by chance')

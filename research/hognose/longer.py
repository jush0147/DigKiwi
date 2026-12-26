"""longer.py versus.csv LONG.csv..   The differing locks judged 24 locks on in place of 8, same futures."""
import sys, numpy as np
R=[l.strip().split(',') for l in open(sys.argv[1])]; L={}
for f in sys.argv[2:]:
    for l in open(f):
        r=l.strip().split(',')
        if len(r)==7 and r[1]: L[r[0]]=r
BASE=100/185.22; rng=np.random.default_rng(1)
out=open('longer.csv','w'); a=[];b=[];g=[]; miss=0; mis=0
for r in R:
    if not r[1]: out.write(','.join(r)+'\n'); continue
    x=r
    if r[1]=='0':
        if r[0] not in L: miss+=1; continue
        x=L[r[0]]; mis+= x[1]!=r[1] or x[2]!=r[2]
    out.write(','.join(x)+'\n'); a.append(float(r[3])); b.append(float(x[3])); g.append(r[0].rsplit('-',1)[0])
out.close(); a,b=np.array(a),np.array(b); u,at=np.unique(g,return_inverse=True)
I=rng.integers(0,len(u),(10000,len(u))); N=np.bincount(at); m=lambda v:(v.mean(),np.bincount(at,v,len(u))[I].sum(1)/N[I].sum(1))
p=lambda c:100/(BASE-c)-100/BASE
A,B=m(a),m(b); d=p(B[1])-p(A[1])
print('missing',miss,'mismatch',mis,'locks',len(a),'games',len(u))
for n,q in(('8',A),('24',B)): print(n,'locks on: pieces/100 rows more than V2 Wide %+.2f [%+.2f, %+.2f]'%(p(q[0]),*np.percentile(p(q[1]),[2.5,97.5])))
print('24 minus 8: %+.2f [%+.2f, %+.2f]'%(p(B[0])-p(A[0]),*np.percentile(d,[2.5,97.5])))
k=np.array([r[1]=='0' for r in R if r[1]]); print('differing: corr 8 vs 24 %.2f'%np.corrcoef(a[k],b[k])[0,1], 'spread %.2f %.2f'%(a[k].std(),b[k].std()))

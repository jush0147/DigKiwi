import numpy as np,collections
P=[(a,b) for a in range(10) for b in range(10) if a!=b]
X=np.array([[a==i for i in range(10)]+[b==i for i in range(1,10)]+[abs(a-b)==1,abs(a-b)==2] for a,b in P],float);W=np.linalg.pinv(X)[19]
for f,k in(('p1.csv',2),('p2.csv',3)):
  R=collections.defaultdict(dict)
  for l in open(f):
    v=l.strip().split(',')
    if len(v)!=4+2*k: continue
    R[v[0],int(v[1])][int(v[2]),int(v[3])]=[float(x) for x in v[4:]]
  B=sorted({b for b,m in R if m==3 and len(R[b,3])==90});print(f,len(B),'boards')
  A={m:np.array([[R[b,m][p][:k] for p in P] for b in B]) for m in range(4)}
  E=[A[m].sum(2)@W for m in range(4)];cap=A[0][:,:,k-1].mean(1)
  for m in range(4): print('  mode',m,f'mean {A[m].sum(2).mean():.3f} capped {A[m][:,:,k-1].mean():.3f} d1 {E[m].mean():+.4f} +-{1.96*E[m].std(ddof=1)/len(B)**.5:.4f}','per-threshold',(np.einsum('bpk,p->bk',A[m],W).mean(0)).round(4))
  q=np.argsort(cap)
  for g in np.array_split(q,3): print(f'  capped {cap[g].mean():.2f} n={len(g)}: real d1 {E[0][g].mean():+.3f} +-{1.96*E[0][g].std(ddof=1)/len(g)**.5:.3f}  uncover {E[1][g].mean():+.3f}')

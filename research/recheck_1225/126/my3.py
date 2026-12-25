exec(open('my.py').read().split("for k in (0,1):")[0])
from itertools import combinations
from math import log,exp
for k in (0,1):
  # block level variances
  A=X[:,:,k]/64; va=(A[...,2]-A[...,0]**2)*64/63; vb=(A[...,3]-A[...,1]**2)*64/63; vd=va-vb;md=A[...,0]-A[...,1]
  print('==',k,'block var quantiles',np.round(np.quantile(va,[0,.01,.5,.99,.999,1]),2),'blocks var>4:',(va>4).sum(),(vb>4).sum())
  full=vd.mean(1);o=np.argsort(-abs(full))[:8];print('top boards v',np.round(full[o],2),'m',np.round(md.mean(1)[o],2),'va,vb',np.round(va.mean(1)[o],2),np.round(vb.mean(1)[o],2))
  # block independence of mean: between-block var vs within/64
  within=(va+vb-2*(A[...,4]-A[...,0]*A[...,1])*64/63)/64
  print('block indep ratio',md.var(1,ddof=1).mean()/within.mean())
  for t in (2.1,2.9):
    T=log(t);a,b=T/.54,T*T/2/.54**2;r=[]
    for n in (1,2,3,4,5,6,7):
      g=0;h=0;W=0;c=list(combinations(range(8),n))
      for u in c:
        u=list(u);w=[j for j in range(8) if j not in u]
        m1,m2=md[:,u].mean(1),md[:,w].mean(1);v1,v2=vd[:,u].mean(1),vd[:,w].mean(1)
        g+=((np.sign(a*m1+b*v1)-np.sign(m1))/2*(a*m2+b*v2)).mean()/len(c); W+=(np.sign(v1)*v2).mean()/len(c)
      r.append((64*n,round(exp(G*g),2),round(W,3)))
    print(t,r)
  # scan: drop the 5% extreme boards
  keep=abs(full)<np.quantile(abs(full),.95);h1,h2=vd[:,:4].mean(1),vd[:,4:].mean(1)
  print('corr w/o top5%',np.corrcoef(h1[keep],h2[keep])[0,1],'spearman',np.corrcoef(h1.argsort().argsort(),h2.argsort().argsort())[0,1],'sel w/o',(np.sign(h1)*h2)[keep].mean())
# registered baseline sign(m1) vs shrunk 4 predictors
def z(k):
    r=st(range(4),k),st(range(4,8),k); return r[0][0],r[0][1],r[1][0],r[1][1]
m1,v1,m2,v2=z(1);w=z(0)
for t in (2.1,2.9):
  T=log(t);a,b=T/.54,T*T/2/.54**2;L=[]
  for x,y,base in ((np.c_[m1,v1,w[0],w[1]],a*m2+b*v2,m1),(np.c_[m2,v2,w[2],w[3]],a*m1+b*v1,m2)):
    o=np.zeros(N)
    for sd in seeds:
      tr=seed!=sd;o[~tr]=x[~tr]@np.linalg.lstsq(x[tr],y[tr],rcond=None)[0]
    L.append((np.sign(o)-np.sign(base))/2*y)
  print(t,'4pred vs registered mean baseline: half1->2',ci(lambda i:exp(G*L[0][i].mean())),'both',ci(lambda i:exp(G*(L[0]+L[1])[i].mean()/2)))

exec(open('my.py').read().split("for k in (0,1):")[0])
from math import log,exp
# third cumulant from cov(block mean, block variance)=k3/64
for k in (0,1):
  A=X[:,:,k]/64
  def k3(j,jj,bl):
    m=A[:,bl,j];v=(A[:,bl,jj]-m**2)*64/63
    return 64*((m-m.mean(1,keepdims=True))*(v-v.mean(1,keepdims=True))).sum(1)/(len(bl)-1)
  va=(A[...,2]-A[...,0]**2)*64/63; vb=(A[...,3]-A[...,1]**2)*64/63
  al=list(range(8));print('k',k,'mean k3 a',ci(lambda i:k3(0,2,al)[i].mean()),'b',ci(lambda i:k3(1,3,al)[i].mean()))
  h1,h2=list(range(4)),list(range(4,8));d=0;vv=0
  for x,y in ((h1,h2),(h2,h1)):
    s=np.sign((va-vb)[:,x].mean(1)); d=d+s*(k3(0,2,y)-k3(1,3,y))/2; vv=vv+s*(va-vb)[:,y].mean(1)/2
  print(' wilder minus tamer: k3',ci(lambda i:d[i].mean()),'v',ci(lambda i:vv[i].mean()))
  for t in(2.1,2.9):
    q=log(t)/.54;print(t,'log value var term',q*q/2*vv.mean(),'k3 term',ci(lambda i:q**3/6*d[i].mean()))

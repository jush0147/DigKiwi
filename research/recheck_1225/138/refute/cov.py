import re
src=open('out138/refute/r.py').read().split("rng=np.random")[0]
exec(src)
rng=np.random.default_rng(5)
def cov(x,y,nx,ny,R=1500,b=800):
  c=lo=0;true=y.mean()/x.mean()
  for _ in range(R):
    X=rng.choice(x,nx);Y=rng.choice(y,ny)
    s=Y[rng.integers(0,ny,(b,ny))].mean(1)/X[rng.integers(0,nx,(b,nx))].mean(1)
    q=np.percentile(s,[2.5,97.5]);c+=q[0]<=true<=q[1];lo+=q[1]<true
  return round(c/R,3),round(lo/R,3)
for par in sets:
  for t in(159,160,161):
    x,y=sets[par][0][:,i(t)],sets[par][1][:,i(t)]
    print('parent',par,t,{s:cov(x,y,*s) for s in((24,13),(16,40),(40,53))})
P,N=sets['pool'];y=N[:,i(161)];x=P[:,i(161)]
print('chance top group absent from 13:',(1-1/53)**13)

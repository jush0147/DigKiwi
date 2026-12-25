import sys; sys.argv=['x','p.csv','err1-boards2.csv']; import io,contextlib
src=open('/home/user/digkiwi-arena/research/arena/opus/mistakes.py').read()
with contextlib.redirect_stdout(io.StringIO()): exec(src)
use=CHOICES['with things to count']; fold=np.arange(len(Y))%10; C=np.zeros(Y.shape[:2])
for k in range(10): C[fold==k]=X[fold==k][:,:,use]@learn(X[fold!=k],Y[fold!=k],use)
N=Y[:,:,0]; paid=(Y[:,:,5]+Y[:,:,6])/2; i=np.arange(len(Y))
def say(n,x):
    m=x[rng.integers(0,len(x),(4000,len(x)))].mean(1); print(f'{n:52} {x.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}] rows')
own=paid[i,N.argmin(1)]
say('best of four by the network, against the mean of four',own-paid.mean(1))
say('network + correction, against the network',paid[i,(N+C).argmin(1)]-own)
print('choices changed',((N+C).argmin(1)!=N.argmin(1)).mean().round(3))
# the best that hindsight could pick, choosing by one half and paying by the other
say('chosen by the other half of the futures',((Y[i,Y[:,:,6].argmin(1),5]+Y[i,Y[:,:,5].argmin(1),6])/2)-own)
gap=N-N.min(1,keepdims=True); P_=list(itertools.combinations(range(4),2)); D=pair(Y[:,:,[0,5,6]]); DC=pair((N+C)[...,None])[...,0]; g=np.stack([np.maximum(gap[:,a],gap[:,b]) for a,b in P_],1)
for lo,hi in ((0,.3),(.3,.6),(.6,1),(1,9)):
    w=(g>=lo)&(g<hi); e=lambda d:((d-D[...,1])*(d-D[...,2]))[w].mean()/2; print(f'pairs with the worse one {lo}-{hi} behind: {w.sum():5} squared error {e(D[...,0]):.3f} -> {e(DC):.3f}, true spread {(D[...,1]*D[...,2])[w].mean()/2:.3f}')

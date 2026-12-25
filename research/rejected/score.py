"""score.py NET..   Squared error on the 5,144 decisions with known outcomes, for networks on top of the tables of small.bin."""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
z=np.load('../elsewhere/err.npz'); Y,B,tab=z['Y'],z['B'],z['tab']; n=len(Y); X=feats(B.reshape(-1,8)); XM=feats(B.reshape(-1,8),True)
P=list(itertools.combinations(range(4),2)); pr=lambda a:np.stack([a[:,i]-a[:,j] for i,j in P],1); p1,p2=pr(Y[:,:,-2]),pr(Y[:,:,-1]); rng=np.random.default_rng(1); I=rng.integers(0,n,(1000,n))
def show(name,v):
    d=pr(v); e=((d-p1)*(d-p2)).mean(1)/2; m=e[I].mean(1); s=(d*(p1+p2)/2).sum()/(d*d).sum(); print(f'{name:34} {e.mean():.4f} [{np.percentile(m,2.5):.4f}, {np.percentile(m,97.5):.4f}] a said row is {s:.3f} paid, said spread^2 {(d*d).mean()/2:.4f}',flush=True)
for f in ['../missed/dense.bin']+sys.argv[1:]: L=load(f); show(f.split('/')[-1],tab+run(L,X).reshape(n,4)); show('   with its mirror',tab+(run(L,X)+run(L,XM)).reshape(n,4)/2)

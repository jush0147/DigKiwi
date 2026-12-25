"""Same opening, new player dice: V2 Wide 48 Net.  python3 calc.py   (games.csv: seed,published,dice 1,dice 2)"""
import numpy as np
x=np.loadtxt('games.csv',delimiter=',',skiprows=1,usecols=(1,2,3)); x=x[(x<900).all(1)]; n=len(x)
def r(x):
    y=x-x.mean(0); c=y.T@y; return np.mean([c[i,j] for i in range(3) for j in range(3) if i!=j])/np.mean(np.diag(c))
g=np.random.default_rng(0); b=[r(x[g.integers(n,size=n)]) for _ in range(10000)]
print(n,'openings; mean',x.mean(0).round(2),'sd',x.std(0,ddof=1).round(2)); print('pairs',np.corrcoef(x.T)[np.triu_indices(3,1)].round(3))
print(f'variance that repeats {r(x):.3f}',np.percentile(b,[2.5,97.5]).round(3)); print('same count',np.mean([(x[:,i]==x[:,j]).mean() for i,j in((0,1),(0,2),(1,2))]).round(3))

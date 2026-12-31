"""endings.py GOAL.txt FINISH.txt   Chance of finishing by a target lost by the pick (24 draws of 48 futures, reference 3,072), and endings played out on the same real pieces and holes. even - usual, 95% by boards / by games."""
import sys,numpy as np
R=np.random.default_rng(6)
def ci(d,n=20000): return np.percentile([d[R.integers(0,len(d),len(d))].mean() for _ in range(n)],[2.5,97.5])
A=[]
for l in open(sys.argv[1]):
    *_,a,b=l.rstrip('\n').split('\t'); A.append([100*np.nanmean(np.array(x.split(','),float)) for x in (a,b)])
A=np.array(A); d=A[:,1]-A[:,0]; q=ci(d)
print(f'finish by a target, {len(d)} boards, points of probability lost: usual {A[:,0].mean():.3f}, even {A[:,1].mean():.3f}; even - usual {d.mean():+.3f} [{q[0]:+.3f}, {q[1]:+.3f}]; worse on {(d>1e-9).sum()}, better on {(d<-1e-9).sum()}, same on {(abs(d)<=1e-9).sum()}')
F=[l.split() for l in open(sys.argv[2])]; ok=[f for f in F if all(x.isdigit() for x in f[3:5])]
print('endings',len(F),'both finished',len(ok),'different seeds',len({f[0] for f in F}))
X=np.array([[int(f[3]),int(f[4])] for f in ok]); d=(X[:,1]-X[:,0]).astype(float); q=ci(d)
print(f'locks to finish: usual {X[:,0].mean():.3f}, even {X[:,1].mean():.3f}; even - usual {d.mean():+.3f} [{q[0]:+.3f}, {q[1]:+.3f}]; more locks in {(d>0).sum()}, fewer in {(d<0).sum()}, same in {(d==0).sum()}; largest {d.max():+.0f} / {d.min():+.0f}')

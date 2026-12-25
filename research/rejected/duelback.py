"""duelback.py   How much of a duel's true outcome do the leaves explain when their values are nearly exact (duel-in.csv, duel-back.csv)?"""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(',')
    if len(v)==52: A[v[0],v[1]]=[float(v[2]),float(v[-2]),float(v[-1])]
T=np.loadtxt('duel-back.csv',delimiter=','); keys=[tuple(l.split(',')[:2]) for l in open('duel-in.csv')][::2]; n=len(T)//2; keys=keys[:n]
G=np.array([A[k] for k in keys]); gap,h=G[:,0],G[:,1:]; g=h.mean(1); c=np.mean(h[:,0]*h[:,1]); D=T[0::2][:n]-T[1::2][:n]; r=6
rng=np.random.default_rng(3); I=rng.integers(0,n,(500,n)); print(n,'duels, truth: second better in truth sd',np.std(g))
def show(name,d1,d2):  # two independent readings of how much worse the second is
    b=-((d1+d2)/2*g).sum()/(d1*d2).sum(); left=np.mean((-b*d1-h[:,0])*(-b*d2-h[:,1])+(-b*d1-h[:,1])*(-b*d2-h[:,0]))/2; d=(d1+d2)/2; win=np.where(d<0,g,0); m=win[I].mean(1)
    print(f'{name:24} explains {1-left/c:.3f}, a said row is {b:.2f}, other choice in {np.mean(d<0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}] rows a duel',flush=True)
show('network',gap,gap)
for j in range(r): show(f'after {j+1} reveals',gap+D[:,j],gap+D[:,r+j])

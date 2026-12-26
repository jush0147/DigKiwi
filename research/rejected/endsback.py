"""endsback.py   The strict version of duelback.py: every last board of both choices gets its nearly exact value, then each choice counts as its best."""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(',')
    if len(v)==52: A[v[0],v[1]]=[float(v[-2]),float(v[-1])]
T=np.loadtxt('ends-back.csv',delimiter=','); K=[l.strip().split(',') for l in open('ends-key2.csv')]; r=6; G={}
for i,k in enumerate(K): G.setdefault((k[0],k[1]),([],[]))[int(k[2])].append(i)
G={k:v for k,v in G.items() if v[0] and v[1]}; said=np.array([float(k[3]) for k in K]); keys=list(G); n=len(keys); h=np.array([A[k] for k in keys]); g=h.mean(1); c=np.mean(h[:,0]*h[:,1])
rng=np.random.default_rng(3); I=rng.integers(0,n,(500,n)); same=np.mean([len(set(said[G[k][0]])&{said[G[k][1]].min()})>0 for k in keys]); print(n,'duels; both reach the same best board in %.3f'%same)
soft=lambda v,s: v.min() if s==0 else v.min()-s*np.log(np.exp(-(v-v.min())/s).sum())
def show(name,d1,d2):
    b=-((d1+d2)/2*g).sum()/(d1*d2).sum(); left=np.mean((-b*d1-h[:,0])*(-b*d2-h[:,1])+(-b*d1-h[:,1])*(-b*d2-h[:,0]))/2; d=(d1+d2)/2; win=np.where(d<0,g,0); m=win[I].mean(1)
    print(f'{name:36} explains {1-left/c:.3f}, a said row is {b:.2f}, other choice in {np.mean(d<0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}] rows a duel',flush=True)
def gaps(v,s): return np.array([soft(v[G[k][0]],s)-soft(v[G[k][1]],s) for k in keys])
for s in (0,.1,.2,.3,.5):
    d=gaps(said,s); show(f'network, sum over ends {s}',d,d)
    for j in (0,2,5): v1,v2=said+T[:,j],said+T[:,r+j]; v=(v1+v2)/2; show(f'   after {j+1} reveals',gaps(v,s),gaps(v,s))

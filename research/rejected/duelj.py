"""duelj.py JUDGES.csv NAMES   How much of the true difference between the two choices does each search see?"""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(',')
    if len(v)==52: A[v[0],v[1]]=[float(v[2]),float(v[-2]),float(v[-1])]
names=open(sys.argv[2]).read().split(); J=[]; H=[]
for l in open(sys.argv[1]):
    v=l.strip().split(',')
    if len(v)==3+len(names) and (v[0],v[1]) in A: a=A[v[0],v[1]]; assert abs(a[0]-float(v[2]))<2e-3; H.append(a[1:]); J.append([float(x) for x in v[2:]])
J,H=np.array(J),np.array(H); ok=~np.isnan(J).any(1); print(len(J),'duels,',ok.sum(),'where every search still sees both; seen by each',np.round(1-np.isnan(J).mean(0),3)); J,h=J[ok],H[ok]; g=h.mean(1); n=len(g); c=np.mean(h[:,0]*h[:,1]); rng=np.random.default_rng(3); I=rng.integers(0,n,(500,n))
for k,name in enumerate(['stored gap']+names):
    d=J[:,k]; f=lambda i:(-(d[i]*g[i]).sum()/(d[i]**2).sum()); b=f(slice(None)); left=np.mean((-b*d-h[:,0])*(-b*d-h[:,1])); win=np.where(d<0,g,0); m=win[I].mean(1)
    print(f'{name:12} explains {1-left/c:.3f}, a said row is {b:.2f}, other choice in {np.mean(d<0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}] rows a duel')

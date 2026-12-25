"""duelscore.py NET..   The first choice against the second: how much of the true difference does a network explain, and what would its choice win?"""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(','); 
    if len(v)==52: A[v[0],v[1]]=[float(v[2]),float(v[3]),float(v[-2]),float(v[-1])]
R=[]
for l in open('duel-boards.csv'):
    v=l.strip().split(',')
    if len(v)!=2+2+1+7+7+16+2: continue
    if (v[0],v[1]) in A: a=A[v[0],v[1]]; assert abs(a[0]-float(v[2]))<2e-4,(a,v[:4]); R.append(a+[float(x) for x in v[4:19]])
R=np.array(R); n=len(R); print(n,'duels'); gap,digs,h=R[:,0],R[:,1],R[:,2:4]; bag=R[:,4]
two=lambda i:np.c_[R[:,5+7*i:8+7*i],bag,R[:,8+7*i:12+7*i]]  # lo hi hold bag c0..c3
S,F=two(0),two(1); old=load('../missed/dense.bin'); o=run(old,feats(S))-run(old,feats(F)); base=gap-o  # what the tables and rows dug say
rng=np.random.default_rng(3); I=rng.integers(0,n,(500,n)); g=h.mean(1); c=np.mean(h[:,0]*h[:,1])
def show(name,d):  # d: how much worse the second is said to be; g: how much better it was
    b=-(d*g).sum()/(d*d).sum(); left=np.mean((-b*d-h[:,0])*(-b*d-h[:,1])); win=np.where(d<0,g,0); m=win[I].mean(1)
    print(f'{name:28} explains {1-left/c:.3f}, a said row is {b:.2f}, other choice in {np.mean(d<0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}] rows a duel',flush=True)
show('old network',gap)
for f in sys.argv[1:]:
    L=load(f); q=run(L,feats(S))-run(L,feats(F)); show(f,base+q); q=(q+run(L,feats(S,True))-run(L,feats(F,True)))/2; show('   with its mirror',base+q); show('   and the old, half each',base+(q+o)/2)

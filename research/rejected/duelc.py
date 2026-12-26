"""duelc.py CALM.csv FUTURES   How much of the true difference do short playouts without luck see, alone and with a search's word?"""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(',')
    if len(v)==52: A[v[0],v[1]]=[float(v[2]),float(v[-2]),float(v[-1])]
W={}; names=open('judges.names').read().split(); at=names.index('64:32')
for l in open('judges.csv'):
    v=l.strip().split(',')
    if len(v)==3+len(names): W[v[0],v[1]]=float(v[3+at])
F=int(sys.argv[2]); C=[];H=[];S=[]
for l in open(sys.argv[1]):
    v=l.strip().split(','); k=(v[0],v[1])
    if k in A and k in W and not np.isnan(W[k]): C.append([float(x) for x in v[3:]]); H.append(A[k][1:]); S.append([A[k][0],W[k]])
C,h,S=np.array(C),np.array(H),np.array(S); n=len(C); L=C.shape[1]//2; g=h.mean(1); c=np.mean(h[:,0]*h[:,1]); rng=np.random.default_rng(3); I=rng.integers(0,n,(500,n)); print(n,'duels')
def show(name,d):
    b=-(d*g).sum()/(d*d).sum(); left=np.mean((-b*d-h[:,0])*(-b*d-h[:,1])); win=np.where(d<0,g,0); m=win[I].mean(1)
    print(f'{name:34} explains {1-left/c:.3f}, a said row is {b:.2f}, other choice in {np.mean(d<0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}]')
def both(name,X):  # ridge, ten-fold
    q=np.zeros(n); f=np.arange(n)*10//n
    for k in range(10): w=f!=k; b=np.linalg.lstsq(X[w],g[w],rcond=None)[0]; q[f==k]=X[f==k]@b
    left=np.mean((q-h[:,0])*(q-h[:,1])); win=np.where(q>0,g,0); m=win[I].mean(1); b=np.linalg.lstsq(X,g,rcond=None)[0]
    print(f'{name:34} explains {1-left/c:.3f}, weights {np.round(-b,2)}, other choice in {np.mean(q>0):.3f}, wins {win.mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}]')
show('16:0 gap',S[:,0]); show('64:32',S[:,1])
for j in range(L):
    a,b=C[:,j],C[:,L+j]; noise=np.mean((a-b)**2)/2; true=np.mean(a*b)
    show(f'{F} futures, {j} more locks',(a+b)/2); print(f'      noise^2 of one future {noise*F/2:.3f}, true^2 {true:.3f}, truth^2 {c:.3f}, both^2 {np.mean((a+b)/2*-g):.3f}')
    both(f'   and 64:32',np.c_[(a+b)/2,S[:,1]])

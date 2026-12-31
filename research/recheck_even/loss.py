"""loss.py FILES..   For each kind of board: how far the pick is from the best lock by the same player's vote over 3,072 futures, mean over 24 draws of 48; usual, even, and even - usual with 95% by boards. Milli-rows of the vote."""
import sys,numpy as np
G={}; miss=0; tot=0
for f in sys.argv[1:]:
    for l in open(f):
        _,k,n,a,b=l.rstrip('\n').split('\t'); a,b=[np.array(x.split(','),float)*1000 for x in (a,b)]; tot+=48; miss+=np.isnan(a).sum()+np.isnan(b).sum(); G.setdefault(k,[]).append((np.nanmean(a),np.nanmean(b),np.nanvar(a,ddof=1),np.nanvar(b,ddof=1)))
print('picks without a value',miss,'of',tot); R=np.random.default_rng(5); X=[]
for k in ('opening','middle','tall','finish','all'):
    A=np.array(sum(G.values(),[]) if k=='all' else G[k]); d=A[:,1]-A[:,0]; q=np.percentile(d[R.integers(0,len(d),(20000,len(d)))].mean(1),[2.5,97.5])
    print(f'{k:8} {len(d):4} boards: usual {A[:,0].mean():.2f}, even {A[:,1].mean():.2f}; even - usual {d.mean():+.2f} [{q[0]:+.2f}, {q[1]:+.2f}]; worse on {(d>1e-9).sum()}, better on {(d<-1e-9).sum()}, same on {(abs(d)<=1e-9).sum()}; worst board {d.max():+.1f}, best {d.min():+.1f}')

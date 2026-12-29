"""refit.py RESULTS     After part A: the expected count fitted again on the 1,000 ordinary games, and what the rule then does. Every game is scored with the fit of the other half of the games.
'old' keeps the old fit and only starts the walk where that fit starts. RESULTS holds leave-trace-*/trace.csv.gz and giveup-*/games.csv."""
import glob, gzip, os, sys, numpy as np, rule
from multiprocessing import Pool
H=os.path.dirname(os.path.abspath(__file__))+'/'
G={}
for f in glob.glob(sys.argv[1]+'/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f,'rt'): s,n,i,r,c=l.strip().split(','); G.setdefault(s,(int(n),[]))[1].append((int(i),int(r),float(c)))
G={s:(n,np.array(x)) for s,(n,x) in G.items()}
some=[l.split(',')[0] for l in open(H+'some.txt')]; good=[s for s in G if G[s][0]<=175]
proof={v[0]:[int(x) or 999 for x in v[3].split()] for f in glob.glob(sys.argv[1]+'/giveup-*/games.csv') for v in (l.split(',') for l in open(f))}; AT=[159,161,167,170,172,175]
half=lambda s:int(s)//7%2
def fit(S):
    X=np.concatenate([np.c_[x[:,1],x[:,2],np.full(len(x),n)-x[:,0]] for n,x in (G[s] for s in S)]); w=1/(.65**2+.2087*X[:,0]); A=np.c_[np.ones(len(X)),X[:,0],X[:,1]]; b=np.linalg.solve((A*w[:,None]).T@A,(A*w[:,None]).T@X[:,2]); e=(X[:,2]-A@b)**2
    v=np.linalg.solve((np.c_[np.ones(len(X)),X[:,0]]*(w**2)[:,None]).T@np.c_[np.ones(len(X)),X[:,0]],(np.c_[np.ones(len(X)),X[:,0]]*(w**2)[:,None]).T@e); return b,v
def play(args):
    name,b,v,T,te=args
    rule.S0,rule.S1=max(v[0],.05)**.5,v[1]**.5; rule.MEAN=b[0]+100*b[1]+b[2]*np.mean([G[s][1][0,2] for s in some]); P,t,cut=rule.solve(T); cut=np.array(cut)
    def leave(s):
        x=G[s][1][:T]; g=x[:,0]+b[0]+b[1]*x[:,1]+b[2]*x[:,2]; o=np.flatnonzero(g>cut[:len(g)]); return int(o[0]) if len(o) else 999
    hit=[s for s in good if G[s][0]<=T and te(s)]; so=[s for s in some if te(s)]
    k=[leave(s)>=G[s][0] for s in hit]; p=np.array([min(np.interp(T,AT,proof[s]),G[s][0],T) for s in so]); q=np.minimum(p,[leave(s) for s in so]); sec=lambda q:np.maximum(10,2+q/4)
    return name,T,sum(k),len(k),sec(p).sum(),sec(q).sum(),len(so),cut[[32,60,100,140]]
old=(np.array([-8.370,1.8660,1.363]),np.array([.650**2,.4568**2]))
class A:
    def __init__(s,h): s.h=h
    def __call__(s,x): return s.h is None or half(x)==s.h
F={h:fit([s for s in some if half(s)!=h]) for h in (0,1)}; print('fit',fit(some)); print(F)
jobs=[('old',*old,T,A(None)) for T in (165,167,170,172,175)]+[(f'new{h}',*F[h],T,A(h)) for T in (165,167,170,172,175) for h in (0,1)]
R=Pool(4).map(play,jobs)
for T in (165,167,170,172,175):
    o=[r for r in R if r[1]==T and r[0]=='old'][0]; n=[r for r in R if r[1]==T and r[0]!='old']
    K,N=sum(r[2] for r in n),sum(r[3] for r in n); B,Q=sum(r[4] for r in n),sum(r[5] for r in n); m=sum(r[6] for r in n)
    print(T,f'old {o[2]}/{o[3]} {o[5]/o[6]:.1f}s x{o[2]/o[3]*o[4]/o[5]:.2f}   recalibrated on the other half {K}/{N} {Q/m:.1f}s x{K/N*B/Q:.2f}', o[7].round(1), n[0][7].round(1))

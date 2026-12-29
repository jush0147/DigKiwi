"""floor_games.py RESULTS     The same on stored offline games: real hits of at most 170, 172 and 175 pieces kept, and the time of 1,000 ordinary games. Also how well the count is known at every lock. Afterwards, not registered."""
import sys, glob, gzip, numpy as np
import os, rule; L=os.path.dirname(os.path.abspath(__file__)); R=sys.argv[1]
rule.H=.1; rule.x=np.arange(700)*.1+145; rule.S0,rule.S1=.655**.5,.2073**.5; A,B,C=-8.126,1.8588,1.286
G={}
for f in glob.glob(R+'/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f,'rt'):
        s,n,i,r,c=l.strip().split(','); G.setdefault(s,(int(n),[]))[1].append((int(r),float(c)))
lst={k:[l.strip().split(',') for l in open(f'{L}/{k}.txt')] for k in('good','some')}
good=[(s,G[s][0]) for s,n in lst['good'] if s in G and G[s][0]==int(n)]; some=[(s,G[s][0]) for s,_ in lst['some'] if s in G]
E={s:np.array([i+A+B*r+C*c for i,(r,c) in enumerate(x)]) for s,(n,x) in G.items()}
print(len(good),'good',len(some),'ordinary; ordinary mean',np.mean([n for _,n in some]).round(2))
print('error of the count, ordinary games: lock, mean, sd, sd by the model, correlation with the final count')
for i in (0,4,8,12,16,20,24,32,48,64):
    e=np.array([E[s][i] for s,n in some]); n=np.array([n for _,n in some]); r=np.array([G[s][1][i][0] for s,_ in some]); ok=np.isfinite(e); print(i,(e-n)[ok].mean().round(2),(e-n)[ok].std().round(2),((.655+.2073*r[ok]).mean()**.5).round(2),np.corrcoef(e[ok],n[ok])[0,1].round(2))
rng=np.random.default_rng(1)
proof={v[0]:[int(x) or 999 for x in v[3].split()] for f in glob.glob(R+'/giveup-*/games.csv') for v in (l.split(',') for l in open(f))}; AT=[159,161,167,170,172,175]
for st in (2.,3.):
  rule.START=st
  for T in (170,172,175):
    out=[]
    hit=[s for s,n in good if n<=T]
    for fl in (10.,5.,0.):
        _,_,cut=rule.solve(T,fl); cut=np.array(cut)
        def at(s,n):
            e=E[s][:T]; o=np.flatnonzero(e>cut[:len(e)]); return int(o[0]) if len(o) else 999
        keep=np.array([at(s,0)>=n for s,n in good if n<=T]); q=np.array([min(at(s,n),n,T,np.interp(T,AT,proof[s])) for s,n in some]); t=np.maximum(fl,st+q/4); out.append((keep,t))
    I=rng.integers(0,len(some),(4000,len(some))); K=rng.integers(0,len(hit),(4000,len(hit))); b=out[0]
    for fl,(k,t) in zip((10,5,0),out):
        x=k.mean()/t.mean()/(b[0].mean()/b[1].mean()); X=k[K].mean(1)/t[I].mean(1)/(b[0][K].mean(1)/b[1][I].mean(1)); print(f'start {st:.0f}, target {T} ({len(hit)} real hits), floor {fl}: keeps {k.mean():.0%}, {t.mean():.1f} s a try, x{x:.2f} [{np.percentile(X,2.5):.2f}, {np.percentile(X,97.5):.2f}]',flush=True)

"""lines.py     How the lines for whole races should move: the old rule swings for ever, the one of curve.py (the last block, first three rows) stands still at the right place within 300 turns. Made-up races, no player."""
# the lines alone, at the real size: 4096 games, 16 locks a turn, races of 100 rows that take N pieces (log-normal, 250, sd 6%) whatever the line is; a lost game stops when it is given up (a third later than half way)
import numpy as np, sys
K=16; S=0.5**((K-.5-np.arange(K))/2); rng=np.random.default_rng(0)
def run(rule, start, turns=3000):
    T=np.array(start,float); n=4096; kind=rng.integers(0,K,n); g=np.floor(T[kind]+rng.random(n)); N=250*np.exp(.06*rng.standard_normal(n)); t=rng.random(n)*200; rec=[]
    for i in range(turns):
        t+=16; win=N<=g; end=t>=np.where(win,N,np.maximum(g*.85,1)); G=np.bincount(kind[end],minlength=K); V=np.bincount(kind[end&win],minlength=K)
        T=np.clip(T*np.exp(rule(G,V)),100,1210); m=end.sum(); kind[end]=rng.integers(0,K,m); g[end]=np.floor(T[kind[end]]+rng.random(m)); N[end]=250*np.exp(.06*rng.standard_normal(m)); t[end]=0; rec.append(T.copy())
    return np.array(rec)
old=lambda G,V:.01*(S*G-V)
def new(a): return lambda G,V:a*(S*G-V)/np.maximum(G,1)
from statistics import NormalDist
true=250*np.exp(.06*np.array([NormalDist().inv_cdf(s) for s in S])); ks=[0,6,12,15]; print('true      ',np.round(true[ks]))
for name,rule,st in (('old',old,np.full(K,1204.)),('new .002',new(.002),true*1.15),('new .004',new(.004),true*1.15),('new .008',new(.008),true*1.15),('new .004 from 1204',new(.004),np.full(K,1204.))):
    r=run(rule,st); print(f'{name:20s}', 'after 300 turns',np.round(r[300][ks]),' last 1000: mean',np.round(r[-1000:].mean(0)[ks]),'lowest',np.round(r[-1000:].min(0)[ks]),'highest',np.round(r[-1000:].max(0)[ks]))
print('by odds: a (share - won) / (share (1 - share))')
def odds(a): return lambda G,V:a*(S*G-V)/np.maximum(G,1)/(S*(1-S))
for name,rule,st in (('.004, 10% too low',new(.004),true*.9),('odds .0005 low',odds(.0005),true*.9),('odds .001 low',odds(.001),true*.9),('odds .001 high',odds(.001),true*1.15),('odds .002 low',odds(.002),true*.9),('odds .001, 2 x',odds(.001),true*2)):
    r=run(rule,st); print(f'{name:20s}', 'after 300 turns',np.round(r[300][ks]),' last 1000: mean',np.round(r[-1000:].mean(0)[ks]),'lowest',np.round(r[-1000:].min(0)[ks]),'highest',np.round(r[-1000:].max(0)[ks]))
print('with a limit')
def lim(a,c): return lambda G,V:np.clip(a*(S*G-V)/np.maximum(G,1)/(S*(1-S)),-c,c)
for name,rule,st in (('.0005 .003 low',lim(.0005,.003),true*.9),('.0005 .003 high',lim(.0005,.003),true*1.15),('.0005 .003, 2 x',lim(.0005,.003),true*2),('.001 .003 low',lim(.001,.003),true*.9),('.001 .003 high',lim(.001,.003),true*1.15),('.001 .003, 2 x',lim(.001,.003),true*2)):
    r=run(rule,st); print(f'{name:20s}', 'after 300 turns',np.round(r[300][ks]),'600',np.round(r[600][ks]),' last 1000: mean',np.round(r[-1000:].mean(0)[ks]),'lowest',np.round(r[-1000:].min(0)[ks]),'highest',np.round(r[-1000:].max(0)[ks]),'lowest ever',np.round(r.min(0)[ks]))

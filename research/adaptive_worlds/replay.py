"""Replay stopping rules on recorded futures.  replay.py FOLDER [final]
Odd seeds choose the rule. Even seeds are only read with `final`, once.
With `all`, every seed and only the fixed rule of the registered repeat."""
import gzip, glob, sys, os, numpy as np
FINAL=len(sys.argv)>2; WHOLE=FINAL and sys.argv[2]=='all'; USE,ALL=192,480; rows=[]
for f in sorted(glob.glob(sys.argv[1]+'/*.gz')):
    seed=int(os.path.basename(f)[:-3])
    if not WHOLE and seed%2==(1 if FINAL else 0) or seed==880001: continue
    for l in gzip.open(f,'rt'):
        head,locks,*w=l.rstrip('\n').split('|'); h=head.split(','); b=[x.split(':') for x in locks.split()]
        if len(w)<ALL: rows.append((seed,None,None,float(h[3]),float(h[4]))); continue  # one lock only, or already finished: nothing is sampled
        ids={int(i):k for k,(i,_) in enumerate(b)}; X=np.zeros((ALL,len(ids)),'i4')
        for j,x in enumerate(w):
            for y in x.split(): i,c=y.split(':'); X[j,ids[int(i)]]=c
        rows.append((seed,X,np.array([int(v) for _,v in b]),float(h[3]),float(h[4])))
seeds=np.array([r[0] for r in rows]); games=np.unique(seeds); ask=[r for r in rows if r[1] is not None]; print(f'{len(games)} games, {len(rows)} locks, {len(ask)} with sampling')
def value(S,B,n): return S*100+B*(.001+n*15)      # what the engine ranks: sum of credits over n futures, and the bonus
def pick(S,B,n): return int(np.argmax(value(S,B,n)))  # locks are listed in the order of the prefix, as the engine breaks ties
def fixed(X,B,n): return pick(X[:n].sum(0),B,n),n
def adaptive(X,B,c,cap,free,first=8,step=4):
    S,Q=np.cumsum(X[:cap],0),None
    for n in range(first,cap+1,step):
        k=pick(S[n-1],B,n)
        if n==cap: break
        d=(X[:n,k:k+1]-X[:n])*100.+15*(B[k]-B)[None]; m=d.mean(0); s=d.std(0,ddof=1)/n**.5; o=np.arange(len(B))!=k
        if (c*s[o]-m[o]<=free*100).all(): break  # no rival can be better by more than `free` thousandths of a row
    return k,n
rules={f'fixed {n}':(lambda X,B,n=n:fixed(X,B,n)) for n in (12,16,24,36,48,64,96,144,192)}
rules.update({f'adaptive c={c} free={free} cap={cap}':(lambda X,B,c=c,cap=cap,free=free:adaptive(X,B,c,cap,free)) for cap in (96,192) for free in (0,10,30) for c in (1,1.5,2,2.5,3)})
if WHOLE: rules={k:v for k,v in rules.items() if k in ('fixed 12','fixed 24','fixed 48','fixed 96','adaptive c=2 free=30 cap=192')}
out={}
for k,f in rules.items():
    g,n=np.zeros(len(rows)),np.zeros(len(rows)); j=0
    for i,(s,X,B,_,_) in enumerate(rows):
        if X is None: continue
        a,n[i]=f(X,B); q=X[USE:].mean(0)+.15*B; r=fixed(X,B,48)[0]; g[i]=(q[a]-q[r])/1000
    out[k]=(g,n)
ix=[np.flatnonzero(seeds==s) for s in games]; sm=lambda v:np.array([v[i].sum() for i in ix]); num=np.array([len(i) for i in ix]); boot=np.random.default_rng(0).integers(len(games),size=(10000,len(games)))
print('rows per lock against fixed 48, 95% interval by game | futures: mean, 90th percentile | other lock than fixed 48')
for k,(g,n) in out.items():
    t=sm(g)[boot].sum(1)/num[boot].sum(1); lo,hi=np.percentile(t,[2.5,97.5]); print(f'{k:32s} {g.mean()*1e3:+7.3f} [{lo*1e3:+.3f}, {hi*1e3:+.3f}] thousandths | {n.mean():6.1f} {np.percentile(n,90):5.0f} | {(g!=0).mean():.1%}')
p,w=np.mean([r[3] for r in rows]),np.mean([r[4] for r in rows])/48; print(f'time: {p:.1f} ms before the futures, {w:.2f} ms per future')

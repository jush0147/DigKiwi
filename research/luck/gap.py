"""How much of what garbage alone does to a game do the distances between neighbouring holes explain?
gap.py FIT.csv.gz TEST.csv.gz STREAMS   (run in research/luck; STREAMS are the garbage streams of the crossed games)
Effects are fitted on the 4,987 and 4,998 public seeds and judged on the 4,000 crossed blocks (Kite)."""
import sys, glob, io, contextlib, numpy as np
M=(1<<64)-1
argv=sys.argv; sys.argv=[argv[0]]+argv[1:3]
with contextlib.redirect_stdout(io.StringIO()): import holes as H
mix=lambda b,k:(((b^(k*0x9e3779b97f4a7c15&M))*0xbf58476d1ce4e5b9)&M)^((b<<29|b>>35)&M)
blocks=[(int(f.split('-')[-1][:-4]),*map(int,l.split(','))) for f in sorted(glob.glob('results/cross/kite-*.csv')) for l in open(f)]
if argv[3]=='seeds':
    print('\n'.join(str(mix(b,i*4+k+1)) for b,i,*_ in blocks for k in (2,3))); sys.exit()
hole=np.array([[int(c) for c in l.split(',')[1]] for l in open(argv[3])]); n=np.array([x[2:] for x in blocks],float)
ok=(n<999).all(1); n=n[ok]; keep=np.repeat(ok,2); hole=hole[keep]; print(len(n),'blocks')
# n columns: pieces 0 garbage 2, 0 3, 1 2, 1 3
y=n-n.mean(); a,b=y[:,[0,2]],y[:,[1,3]]; m=np.c_[a.mean(1),b.mean(1)]
own=np.c_[a[:,0]*a[:,1],b[:,0]*b[:,1]].mean(1)
F=np.vstack([H.fit[0],H.test[0]]); Y=np.r_[H.centred(H.fit[2]),H.centred({s:v for s,v in H.test[2].items() if s!='wide_v0'})]
rng=np.random.default_rng(0); pick=rng.integers(len(n),size=(4000,len(n))); var=(y**2).mean()
print(f'garbage alone: {own.mean()/var:.1%} of the variance')
def cosines(h):  # what a distance table cannot say: order within the row of holes
    return np.hstack(list(H.garbage(h).values()))
for name,g in (('distance to the next hole',lambda h:H.garbage(h)['step to next']),('next and second',lambda h:np.hstack([H.garbage(h)[k] for k in ('step to next','step to second')])),('all local features',cosines)):
    X=g(F); p=H.ridge(X,Y,H.penalty(X,Y))(g(hole)).reshape(-1,2); p=p-p.mean()
    c,v=(p*m).mean(1),(p*p).mean(1); e=lambda i:c[i].mean(-1)**2/v[i].mean(-1)
    all_=np.arange(len(n)); r=e(pick)/own[pick].mean(1); lo,hi=np.percentile(r,[2.5,97.5]); q=e(pick)/var; l2,h2=np.percentile(q,[2.5,97.5])
    print(f'{name:28s} explains {e(all_)/var:.1%} [{l2:.1%}, {h2:.1%}] of the variance, {e(all_)/own.mean():.0%} [{lo:.0%}, {hi:.0%}] of what garbage alone does; best multiple {c.mean()/v.mean():.2f}')

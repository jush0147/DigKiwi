import json, numpy as np, sys
B=[json.loads(l) for l in open(sys.argv[1])]; n=len(B); rng=np.random.default_rng(7)
seeds=sorted({b['seed'] for b in B}); G=np.array([seeds.index(b['seed']) for b in B]); print(n,'boards',len(seeds),'games', 'games x boards', np.bincount(G).min(), np.bincount(G).max())
W=rng.multinomial(len(seeds),np.ones(len(seeds))/len(seeds),10000)          # resample whole games
def ci(x):                                                                    # x: per-board values -> mean and interval by game
    s=np.bincount(G,x,len(seeds)); c=np.bincount(G,minlength=len(seeds)); r=(W@s)/(W@c); return f'{x.mean():+.4f} [{np.percentile(r,2.5):+.4f}, {np.percentile(r,97.5):+.4f}]'
C={k:np.array([b[k] for b in B]) for k in ('c_flux','c_leaf','c_net')}
for T in (16,24,32):
    a=np.array([b[f'h4_d{T}'] for b in B],float); h=np.array([b[f'h9_d{T}'] for b in B],float); K=a.shape[1]
    m=a.mean(1); v=a.var(1,ddof=1); print(f'T={T} noise {v.mean():.3f}, signal {m.var(ddof=1)-v.mean()/K:.3f}')
    for k,c in C.items():
        p=np.zeros(n)
        for g in range(5):                                                     # constant from the other games
            o=G%5==g; p[o]=(m+c)[~o].mean()-c[o]
        print('  bias2',k,ci((m-p)**2-v/K))
    # what holes 5..9 tell, straight from the paired difference of the two means
    d=a-h; print('  holes 5-9: variances',ci(v-h.var(1,ddof=1)),' paired',ci(d.mean(1)**2-d.var(1,ddof=1)/K), 'mean diff',round(d.mean(),3),'sd of a pair',round(d.std(),2))
    # does more weight on the network help, games held out
    y=m+C['c_leaf']; x=C['c_net']-C['c_leaf']; e0=np.zeros(n); e1=np.zeros(n)
    for g in range(5):
        o=G%5==g; A=np.c_[np.ones((~o).sum()),x[~o]]; w=np.linalg.lstsq(A,y[~o],rcond=None)[0]; e1[o]=(y[o]-w[0]-w[1]*x[o])**2; e0[o]=(y[o]+x[o]-(y+x)[~o].mean())**2
    w=np.linalg.lstsq(np.c_[np.ones(n),x],y,rcond=None)[0]; print('  weight of the network',round(-w[1],3),'held-out gain',ci(e0-e1))

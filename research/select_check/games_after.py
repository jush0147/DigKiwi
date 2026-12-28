"""After the registered reading: do lucky and unlucky openings gain alike? The two games of a pair are both chance, so openings are split by their mean."""
import sys, csv, numpy as np
R=[r for f in sys.argv[1:] for r in csv.DictReader(open(f))]; a,b=[np.array([int(r[k]) for r in R]) for k in ('base_locks','sel_locks')]; d=b-a; m=(a+b)/2; g=np.random.default_rng(2)
q=np.quantile(m,[0,.25,.5,.75,1]); print('corr of the two games of a pair %.2f; spread of the gap %.2f'%(np.corrcoef(a,b)[0,1],d.std()))
for i in range(4):
    k=(m>=q[i])&((m<q[i+1])|(i==3)); print(f'  openings of mean {q[i]:.1f} to {q[i+1]:.1f}: {k.sum()} pairs, {d[k].mean():+.2f} +- {d[k].std()/k.sum()**.5:.2f}')
for t in (180,178,175,172,170):
    w=g.integers(0,len(a),(4000,len(a))); x=((b<=t)[w].mean(1)/np.maximum((a<=t)[w].mean(1),1e-9)); print(f'  <={t}: {(a<=t).sum()} and {(b<=t).sum()}, {(b<=t).sum()/(a<=t).sum():.2f} times [{np.percentile(x,2.5):.2f}, {np.percentile(x,97.5):.2f}]')

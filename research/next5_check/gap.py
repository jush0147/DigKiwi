"""gap.py boards_64.jsonl     Neon's #393 again from the published prices: the split-half gain under Next-5, the gain with the future known, and what is left of the latter when every move of a board is given the same mean."""
import sys
import json,numpy as np
r=[json.loads(l) for l in open(sys.argv[1])]
rng=np.random.default_rng(1); A=[(np.array(x['costs_a'])/1000,np.array(x['costs_b'])/1000) for x in r]
om=np.array([np.mean([(c[:,0]-c.min(1)).mean() for c in p]) for p in A])
cv=np.array([np.mean([p[1-i][:,0].mean()-p[1-i][:,p[i].mean(0).argmin()].mean() for i in (0,1)]) for p in A])
pc=sum(x['mid_choice'] for x in r)/sum(x['mid_locks'] for x in r)
I=rng.integers(0,64,(20000,64))
def ci(f): b=f(I); return np.percentile(b,[2.5,97.5]).round(4)
print('p',pc,'omni',om.mean().round(4),ci(lambda i:om[i].mean(1)),'next5',cv.mean().round(4),ci(lambda i:cv[i].mean(1)),'share',(cv.mean()/om.mean()).round(4),ci(lambda i:cv[i].mean(1)/om[i].mean(1)))
pct=lambda v:100*v*pc/.535
print('percent of pace',pct(cv.mean()).round(3),pct(ci(lambda i:cv[i].mean(1))).round(3),'omni',pct(om.mean()).round(2)); 
v=pct(om.mean())/100; print('pieces omni',183.2*(1/(1+v)-1), 'next5',183.2*(1/(1+pct(cv.mean())/100)-1))
# two equal moves with only noise: per-world best still "gains"
sd=[]; 
for p in A:
    c=np.concatenate(p); d=c-c.mean(0); sd.append((d[:,0]-d.min(1)).mean())
print('per-world gain left after every move is given the same mean',np.mean(sd).round(4))
g=[x['wide_gaps_milli'][1] if x['wide_gaps_milli'][0]==0 else x['wide_gaps_milli'][0] for x in r]; print('boards with second move within 100 / above',sum(v<=100 for v in g),sum(v>100 for v in g)); print(sorted(g)[:12])

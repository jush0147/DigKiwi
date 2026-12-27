import sys,numpy as np
P={}
for f in sys.argv[1:]:
    for l in open(f):
        v=l.rstrip('\n').split('\t')
        if len(v)==6: P.setdefault(int(v[0]),{})[v[3]]=(int(v[2]),int(v[4]),float(v[5]))
Q=[p for p in P.values() if {'base','same'}<=set(p)]; lost=[p for p in Q if min(p['base'][1],p['same'][1])<0]; R=[p for p in Q if min(p['base'][1],p['same'][1])>=0]
b,s,L=(np.array(x) for x in ([p['base'][1] for p in R],[p['same'][1] for p in R],[p['base'][0] for p in R])); r=np.random.default_rng(1); I=r.integers(0,len(R),(10000,len(R)))
def ci(x): m=x[I].mean(1); return '%+.4f [%+.4f, %+.4f]'%(x.mean(),*np.percentile(m,[2.5,97.5]))
d=(s-b).astype(float); w=(s<=L).astype(float)-(b<=L)
print('pairs',len(R),'lost in either',len(lost)); print('pieces: base %.3f, same %.3f, difference'%(b.mean(),s.mean()),ci(d),'fewer/equal/more',(d<0).sum(),(d==0).sum(),(d>0).sum())
print('finished within 161: base %.4f, same %.4f, difference'%((b<=L).mean(),(s<=L).mean()),ci(w),'only base',(w<0).sum(),'only same',(w>0).sum())
for lo,hi in ((15,17),(18,19),(20,21)):
    k=(L>=lo)&(L<=hi); print(f'left {lo}-{hi}: n {k.sum()}, base {(b<=L)[k].mean():.3f}, same {(s<=L)[k].mean():.3f}, only base {(w[k]<0).sum()}, only same {(w[k]>0).sum()}, pieces {d[k].mean():+.3f}')

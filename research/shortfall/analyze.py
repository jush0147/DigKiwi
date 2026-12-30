"""Frozen primary comparison and conditional diagnostics. Never resample locks."""
import csv,sys,json
from pathlib import Path
from collections import Counter
import numpy as np

turns=[88,100,114,133]
gates=['P5','P1','P2','P1']
gfirst=['F1','F1','F2','F1']
K=16
B=20000
def val(x):
    return round(float(x),6)
def report(mean,samples):
    return [val(mean),*[val(x)for x in np.percentile(samples,[2.5,97.5])]]

def analyze(path):
    with (path/'games.csv').open()as f:
        records=list(csv.DictReader(f))
    index={(int(x['t']),x['arm'],int(x['block']),int(x['pieces']),int(x['holes'])):x for x in records}
    assert len(records)==len(index)==(9+5+7+5)*4*K
    rng=np.random.default_rng(368159)
    draw=rng.integers(0,K,(4,B,K))
    def extract(t,a,field):
        return np.array([[[int(index[t,a,b,p,h][field])for h in range(2)]for p in range(2)]for b in range(K)])
    def vector(arms,field='score'):
        return np.stack([extract(t,a,field)for t,a in zip(turns,arms,strict=True)])
    def estimate(x):
        assert x.shape[:2]==(4,K)
        means=x.reshape(4,K,-1).mean(axis=2)
        reps=np.stack([v[ix].mean(axis=-1)for ix,v in zip(draw,means,strict=True)])
        return dict(total=report(x.mean(),reps.mean(axis=0)),
                    windows={str(t):report(v.mean(),boot)for t,v,boot in zip(turns,means,reps,strict=True)})
    def contrast(arms,ref):
        a=vector(arms)
        b=vector(ref)
        diff=a-b
        return dict(pieces=estimate(diff),digs={str(k):estimate(vector(ref,'d'+str(k))-vector(arms,'d'+str(k)))for k in [2,6,8,12,18]},
                    historic_better=int((diff>0).sum()),equal=int((diff==0).sum()),other_better=int((diff<0).sum()),
                    hits={str(k):estimate((b<=k).astype(int)-(a<=k).astype(int))for k in [156,159]})
    # Conditional ANOVA via independent crossed pairs. Negative estimates
    # of a main-effect variance are possible. No truncation.
    def decompose(y):
        a,b,c,d=[y[:,:,p,h]for p in range(2)for h in range(2)]
        P=(a-c)*(b-d)/2
        H=(a-b)*(c-d)/2
        M=(a-b-c+d)**2/4
        return {'pieces':estimate(P),'holes':estimate(H),'interaction':estimate(M),
                'sum':estimate(P+H+M),'holes_minus_pieces':estimate(H-P)}
    ref=['P0']*4
    base,g=vector(ref),vector(gates)
    summary=dict(n=len(records),locks=sum(int(r['length'])for r in records),
                 status=Counter(r['status']for r in records),
                 primary=contrast(gates,ref),free=contrast(gfirst,['F0']*4),wide=contrast(['W']*4,ref),
                 components=dict(ref=decompose(base),gate=decompose(g),delta=decompose(g-base)))
    summary['arms']={}
    for j,t in enumerate(turns):
        stats={}
        for a in sorted({r['arm']for r in records if int(r['t'])==t}):
            v=extract(t,a,'score')
            delta=v-base[j]
            means=delta.mean(axis=(1,2))
            stats[a]=dict(avg=val(v.mean()),diff=report(delta.mean(),means[draw[j]].mean(axis=-1)),
                          best=int(v.min()),worst=int(v.max()),q=[val(x)for x in np.percentile(v,[10,50,90])],
                          le156=int((v<=156).sum()),le159=int((v<=159).sum()),
                          digs=[val(extract(t,a,'d'+str(k)).mean())for k in [2,6,8,12,18]])
        summary['arms'][t]=stats
    return summary
if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2))

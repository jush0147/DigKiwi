"""Exploratory decomposition, with public state equality on the same tape."""
import json,gzip
from collections import Counter
import numpy as np
from trial import OUT
from verify import advance

def code(o):
    return (o['remaining'],o['garbage_rows'],o['hold'],tuple(o['rows']))

def mass(o):
    return sum(x.bit_count()for x in o['rows'][o['garbage_rows']:])

def compare():
    data=json.loads((OUT/'manifest.json').read_bytes())
    groups=[('G/freeG','G','FG'),('P0/F0','P0','F0'),('P0/W','P0','W'),('G/P0','G','P0')]
    pairs={k:[]for k,_,_ in groups}
    out={}
    for c,g,f in zip(data['cases'],['P5','P1','P2','P1'],['F1','F1','F2','F1'],strict=True):
        root=c['root']
        t,o=root['t'],root['o']
        match={k:Counter()for k,_,_ in groups}
        paths={k:[]for k in ('FG','F0','W')}
        for j in range(0,16,2):
            tapes=sum(c['runs'][j:j+2],[])
            by={(r['i'],r['arm']):r for r in json.load(gzip.open(OUT/f'{t}-{j:02}.json.gz'))}
            for i,tape in enumerate(tapes):
                states,scores={},{}
                for arm in ['P0','G','FG','F0','W']:
                    r=by[i,dict(G=g,FG=f).get(arm,arm)]
                    assert r['status']=='finish'
                    scores[arm]=r['final']['locked']
                    s=o
                    a=[]
                    for k,keys in enumerate(r['trace'][:6]):
                        s=advance(s,keys,tape['q'][k:],tape['h'][o['remaining']-s['remaining']:])
                        a.append(code(s))
                        if k==1 and arm in paths:
                            paths[arm].append(int(s['remaining']<o['remaining']and mass(s)<=mass(o)))
                    states[arm]=a
                for tag,u,v in groups:
                    pairs[tag].append(scores[u]-scores[v])
                    eq=[a==b for a,b in zip(states[u],states[v],strict=True)]
                    for k,y in enumerate(eq,1):
                        if y:match[tag][k]+=1
                    if any(eq[1:]):
                        assert all(eq[eq.index(True,1):])and scores[u]==scores[v]
        out[t]=dict(passes={k:sum(v)for k,v in paths.items()},
                    same={k:[d[j]for j in range(1,7)]for k,d in match.items()})
    a=np.array(pairs['G/freeG'])
    b=np.array(pairs['P0/F0'])
    pairs['change']=a-b
    draw=np.random.default_rng(368159).integers(0,16,(4,20000,16))
    def est(v):
        x=np.array(v).reshape(4,16,4).mean(axis=2)
        boot=np.stack([m[idx].mean(axis=-1)for m,idx in zip(x,draw,strict=True)])
        return dict(mean=x.mean(),windows=x.mean(axis=1).tolist(),
                    ci=np.percentile(boot.mean(axis=0),[2.5,97.5]).tolist())
    return dict(windows=out,scoreDifferences={tag:est(v)for tag,v in pairs.items()})

if __name__=='__main__':
    print(json.dumps(compare(),indent=2))

from access import DATA, HERE, case, gzip, json, sys
from collections import Counter
import numpy as np
sys.path.insert(0,str(HERE.parent/'finite9_precision'))
from evaluate import audit


def collect(n):
    rows=[]
    perf=[Counter(),Counter()]
    cpu=0
    for start in range(0,n,4):
        with gzip.open(DATA/f'batch{start}.jsonl.gz') as f:
            for line in f:
                g=json.loads(line)
                cpu+=g['ticks']/100
                i=len(rows)
                assert g['i']==i and all(g[k]==v for k,v in case(i).items())
                rs=g['arms']
                assert len(rs)==4 and all(r['entry']==rs[0]['entry'] for r in rs)
                assert rs[0]['entry']['spawned']>=g['stage']+9
                seen=[{},{}]
                for j,r in enumerate(rs):
                    a=j%2
                    # Both arms use the screen width. Keep history checks independent.
                    pieces,holes=audit(r,0,seen[a])
                    if not a:
                        p,h=pieces,holes
                    else:
                        assert all(p[k]==pieces[k] for k in p.keys()&pieces.keys())
                        m=min(len(h),len(holes))
                        assert h[:m]==holes[:m]
                    perf[a].update(ticks=r['ticks'],locks=len(r['finite']))
                    perf[a]['peak']=max(perf[a]['peak'],r['rss'])
                    for t in r['finite']:
                        for s in t['performance']['searches']:
                            b=s['branches']
                            count=b['world_promotions']
                            assert a or not count
                            perf[a].update(promotions=count,active=int(count>0),
                                           mlp=sum(x['mlp_evals'] for x in s['phases']))
                        perf[a]['nodes']+=t['nodes']
                first=[]
                for x,y in zip(rs[::2],rs[1::2]):
                    for k,(u,v) in enumerate(zip(x['finite'],y['finite']),1):
                        assert u['before']==v['before']
                        if u['inputs']!=v['inputs']:
                            first.append(k)
                            break
                    else:
                        assert len(x['finite'])==len(y['finite'])
                        first.append(None)
                rows.append(dict(seed=g['seed'],first=first,costs=[len(r['finite']) for r in rs]))
    assert len(rows)==n
    c=np.array([r['costs'] for r in rows]).reshape(n,2,2)
    d=c[:,:,1]-c[:,:,0]
    rng=np.random.default_rng(140)
    ci=np.percentile(d.mean(axis=1)[rng.integers(n,size=(10000,n))].mean(axis=1),[2.5,97.5])
    return dict(cpu=cpu,perf=perf,changes=sum(bool(x) for r in rows for x in r['first']),
                dist=[Counter(c[:,:,a].flatten().tolist()) for a in range(2)],
                mean=c.mean(axis=(0,1)).tolist(),left=(c<=13).sum(axis=(0,1)).tolist(),
                delta=float(d.mean()),ci=ci.tolist(),differences=Counter(d.flatten().tolist()),
                repeated=int((d<0).all(axis=1).sum()),rows=rows)


if __name__=='__main__':
    n=int(sys.argv[1])
    report=collect(n)
    print(report)
    if sys.argv[2]=='pilot':
        assert n==4 and report['cpu']<=200 and report['perf'][1]['promotions']
    else:
        s=json.dumps(report,indent=2)+'\n'
        path=DATA/'summary.json'
        if sys.argv[2]=='write':
            path.write_text(s)
        else:
            assert path.read_text()==s

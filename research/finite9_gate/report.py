from gate import DATA,OLD,load,json,sys
from collections import Counter
import numpy as np


def trunc(x,n):
    return x//n if x>=0 else -((-x)//n)


def score(w):
    assert len(w)==4
    return trunc(75*trunc(sum(w),4)+25*max(w),100)


def margins():
    rows=load(OLD/'scores.jsonl.gz')
    result=Counter()
    gaps=[]
    for a,b in zip(rows[::2],rows[1::2],strict=True):
        for (u,x),(v,y) in zip(a,b):
            if x:
                assert [r[:-1] for r in x]==[r[:-1] for r in y]
                sx,sy=([score(r[-1]) for r in group] for group in (x,y))
                result['points']+=1
                result['changed_vector']+=x!=y
                result['changed_aggregate']+=sx!=sy
                best=min(range(len(x)),key=lambda j:sx[j])
                gap=sorted(sx)[1]-min(sx)
                gaps.append(gap)
                result['tied']+=gap==0
                result['largest_shift_below_gap']+=max(abs((s-t)-(sy[best]-sx[best])) for s,t in zip(sy,sx))<gap
                result["changed_but_below_gap"]+=sx!=sy and max(abs((s-t)-(sy[best]-sx[best])) for s,t in zip(sy,sx))<gap
                result['move_changed']+=u!=v
            if u!=v:
                break
    return dict(result,gap_median=float(np.median(gaps)))


def stream(r):
    p={}
    for t in r['finite']+[dict(before=r['exit'],after_empty_hold=None)]:
        for o in (t['before'],t['after_empty_hold']):
            if o is None:
                continue
            n=o['revealed']
            q=o['current_and_next_five']
            assert 127-sum(1<<'IOTSZJL'.index(c) for c in q[6-n%7:])==o['bag_mask']
            for j,c in enumerate(q,n-6):
                assert p.setdefault(j,c)==c
    return p


def analyze():
    ps=json.loads((DATA/'plans.json').read_text())
    ws=json.loads((DATA/'wide.json').read_text())
    rs=sum([load(DATA/f'batch{i}.jsonl.gz') for i in range(0,16,4)],[])+load(DATA/'wide.jsonl.gz')
    idx={(r['i'],r['j'],r['arm']):r for r in rs}
    assert len(idx)==len(rs)==192
    out=[]
    for i,(p,w) in enumerate(zip(ps,ws,strict=True)):
        t=p['trace']
        rows=t['rows']
        order=sorted(rows,key=lambda x:x['rank'])
        assert order[0]['id']==t['winner']
        assert order[1]['inputs']==p['choices']['second']
        sc=[score(r['scores']) for r in order]
        assert sc==sorted(sc)
        assert w['choice']['id'] not in [r['id'] for r in rows]
        item=dict(seed=p['req']['seed'],generated=t['generated'],survived=len(rows),
                  main_winner_rank=1+rows.index(order[0]),gap=sc[1]-sc[0],
                  wide_rank=1+w['wide']['rows'].index(w['choice']))
        for j in range(4):
            streams=[]
            states=[]
            for k in ('base','second','wide'):
                r=idx[i,j,k]
                assert r['entry']==idx[i,0,'base']['entry']
                assert 1+len(r['finite'])==len(r['added'])
                assert sum(r['added'])==r['exit']['garbage']
                obs=r['finite'][0]['before']
                assert obs['garbage']==sum(v['dug'] for v in r['finite'])
                assert obs not in states
                states.append(obs)
                streams.append(stream(r))
                item.setdefault(k,[]).append(len(r['added']))
            for q in streams[1:]:
                assert all(q[m]==streams[0][m] for m in q.keys()&streams[0].keys())
        out.append(item)
    a={k:np.array([v[k] for v in out]) for k in ('base','second','wide')}
    result={}
    ids=np.random.default_rng(141).integers(16,size=(10000,16))
    for k,x in a.items():
        d=x-a['base']
        result[k]=dict(mean=float(x.mean()),left=int((x<=13).sum()),delta=float(d.mean()),
            ci=np.percentile(d.mean(axis=1)[ids].mean(axis=1),[2.5,97.5]).tolist(),
            wins_ties_losses=[int(x.sum()) for x in (d<0,d==0,d>0)],
            dist=Counter(x.flatten().tolist()),repeat=[v['seed'] for v,u in zip(out,d)
            if u[:2].sum()<0 and u[2:].sum()<0])
    return dict(history=margins(),generated=sum(v['generated'] for v in out),
                survived=sum(v['survived'] for v in out),
                reordered=sum(v['main_winner_rank']!=1 for v in out),
                median_gap=float(np.median([v['gap'] for v in out])),
                cpu=sum(r['ticks'] for r in rs)/100,peak=max(r['rss'] for r in rs),arms=result,rows=out)


if __name__=='__main__':
    r=analyze()
    print({k:v for k,v in r.items() if k!='rows'})
    path=DATA/'summary.json'
    s=json.dumps(r,indent=2)+'\n'
    if sys.argv[1]=='write':
        path.write_text(s)
    else:
        assert path.read_text()==s

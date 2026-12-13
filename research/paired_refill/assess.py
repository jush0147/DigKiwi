from collections import Counter
import numpy as np
from trial import DATA,case,json,gzip,sys


def stream(r,a):
    e=r['entry']
    assert e['garbage']==9 and e==r['finite'][0]['before']
    assert r['exit']==r['continuation'][0]['before']
    assert sum(r['added'])==r['exit']['garbage']
    assert len(r['finite'])==len(r['added'])
    pieces={}
    holes={}
    costs=[len(r['finite'])]
    for segment in ('finite','continuation'):
        finite=segment=='finite'
        dug=0
        for i,t in enumerate(r[segment]):
            o=t['before']
            b=t['performance']['searches'][0]['branches']
            rem=9-dug if finite else 100-e['spawned']-dug
            assert rem==b['actual_remaining']==b['branch_remaining']==b['planned_remaining']
            assert not b['dedicated_endgame'] and not b['wide_endgame']
            assert b['beam_width']==(160 if finite and a else 80)
            if finite:
                assert t['added']==0 and o['garbage']==rem
            else:
                assert o['spawned']-o['garbage']==e['spawned']+dug
            for v in (o,t['after_empty_hold']):
                if v is None:
                    continue
                q=v['current_and_next_five']
                phase=v['revealed']%7
                assert 127-sum(1<<'IOTSZJL'.index(p) for p in q[6-phase:])==v['bag_mask']
                for j,p in enumerate(q,v['revealed']-6):
                    assert pieces.setdefault(j,p)==p
                for j,row in enumerate(v['board_bottom_up'][:v['garbage']][::-1],
                                       v['spawned']-v['garbage']):
                    h=row.index('.')
                    assert holes.setdefault(j,h)==h
            dug+=t['dug']
            if not finite and dug in (3,10) and t['dug']:
                costs.append(len(r['finite'])+i+1)
        assert dug==(9 if finite else 10)
    assert all(holes[j]!=holes[j-1] for j in holes if j-1 in holes)
    return pieces,holes,costs


def per_source(g):
    rs=g['arms']
    assert len(rs)==16 and all(r['entry']==rs[0]['entry'] for r in rs)
    assert all(g[k]==v for k,v in case(g['i']).items())
    assert all(t['before']['spawned']-t['before']['garbage']<g['stage'] or
               t['before']['garbage']!=9 for t in g['roll'])
    entry=rs[0]['entry']
    assert entry['spawned']-9>=g['stage']
    costs=[]
    keys={}
    for i,r in enumerate(rs):
        p,h,c=stream(r,i%2)
        if i%2==0:
            pp,hh=p,h
        else:
            for x,y in ((p,pp),(h,hh)):
                assert all(x[j]==y[j] for j in x.keys()&y.keys())
        # Identical observed history must produce the same finite action.
        history=[]
        for t in r['finite']:
            history.append(json.dumps(t['before'],sort_keys=True))
            assert keys.setdefault((i%2,tuple(history)),t['inputs'])==t['inputs']
        costs.append(c)
    x=np.asarray(costs).reshape(2,4,2,3)
    d=x[:,:,1]-x[:,:,0]
    return dict(seed=g['seed'],stage=g['stage'],dug=entry['spawned']-9,
                diff=g['diverged'],choose=bool(d[0,:,0].sum()<0),
                delta=d.mean(axis=1).tolist(),costs=x.tolist())


def analyze(n):
    rows=[]
    ticks=peak=0
    for i in range(0,n,4):
        with gzip.open(DATA/f'batch{i}.jsonl.gz') as f:
            for line in f:
                g=json.loads(line)
                assert len(rows)==g['i']
                rows.append(per_source(g))
                ticks+=g['ticks']
                peak=max(peak,max(r['rss'] for r in g['arms']))
    assert len(rows)==n
    c=np.array([r['costs'] for r in rows])
    choose=np.array([r['choose'] for r in rows])
    x=c[:,1,:,0]
    y=c[:,1,:,1]
    pick=np.where(choose[:,None,None],y,x)
    rng=np.random.default_rng(13837)
    ids=rng.integers(n,size=(10000,n))
    out=dict(n=n,cpu=ticks/100,rss=peak,diverged=sum(r['diff'] for r in rows),
             chosen=int(choose.sum()),train=np.mean([r['delta'][0][0]*r['choose'] for r in rows]))
    for k,v in [('base',x),('plain',y),('selected',pick)]:
        d=(v-x).mean(axis=1)
        out[k]=dict(mean=v.mean(axis=(0,1)).tolist(),delta=d.mean(axis=0).tolist(),
                    intervals=np.percentile(d[ids].mean(axis=1),[2.5,97.5],axis=0).tolist(),
                    dist=[dict(sorted(Counter(v[:,:,j].flatten().tolist()).items())) for j in range(3)],
                    left=int((v[:,:,0]<=13).sum()))
    return dict(summary=out,rows=rows)


if __name__=='__main__':
    report=analyze(int(sys.argv[1]))
    s=json.dumps(report,indent=2)+'\n'
    path=DATA/'results.json'
    if sys.argv[2]=='write':
        path.write_text(s)
    elif sys.argv[2]=='audit':
        assert s==path.read_text()
    print(report['summary'])
    for r in report['rows']:
        print(r['stage'],r['choose'],r['delta'])

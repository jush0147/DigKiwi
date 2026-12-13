from precision import DATA,case,json,gzip,sys
from itertools import combinations
from collections import Counter
import numpy as np


def audit(r,a,seen):
    e=r['entry']
    assert e['garbage']==9 and e==r['finite'][0]['before']
    assert not r['continuation']
    assert sum(r['added'])==r['exit']['garbage']
    assert r['exit']['spawned']==e['spawned']+sum(r['added'])
    pieces={}
    history=[]
    def watch(o):
        q=o['current_and_next_five']
        assert len(q)==6
        n=o['revealed']
        tail=q[6-n%7:]
        assert len(tail)==len(set(tail))
        assert 127-sum(1<<'IOTSZJL'.index(p) for p in tail)==o['bag_mask']
        for j,p in enumerate(q,n-6):
            assert pieces.setdefault(j,p)==p
    rem=9
    for t,extra in zip(r['finite'],r['added'],strict=True):
        o=t['before']
        watch(o)
        history.append(json.dumps(o,sort_keys=True))
        assert seen.setdefault((a,tuple(history)),t['inputs'])==t['inputs']
        empty=o['hold'] is None and t['inputs'][0]=='Hold'
        assert empty==(t['after_empty_hold'] is not None)
        if empty:
            watch(t['after_empty_hold'])
        b=t['performance']['searches'][0]['branches']
        assert rem==o['garbage']==b['actual_remaining']==b['branch_remaining']==b['planned_remaining']
        assert not b['dedicated_endgame'] and not b['wide_endgame']
        assert b['beam_width']==[80,160][a]
        assert not t['added'] and rem>0
        rem-=t['dug']
    assert rem==0
    watch(r['exit'])
    holes=[row.index('.') for row in r['exit']['board_bottom_up'][:r['exit']['garbage']][::-1]]
    assert holes[0]!=e['board_bottom_up'][0].index('.')
    assert all(x!=y for x,y in zip(holes,holes[1:]))
    return pieces,holes


def collect(n):
    rows=[]
    perf=[]
    for start in range(0,n,4):
        with gzip.open(DATA/f'batch{start}.jsonl.gz') as f:
            for line in f:
                g=json.loads(line)
                i=len(rows)
                assert g['i']==i and all(g[k]==v for k,v in case(i).items())
                assert all(t['before']['spawned']-t['before']['garbage']<g['stage'] or
                           t['before']['garbage']!=9 for t in g['roll'])
                rs=g['arms']
                assert len(rs)==40 and all(r['entry']==rs[0]['entry'] for r in rs)
                assert rs[0]['entry']['spawned']>=g['stage']+9
                seen={}
                for j,r in enumerate(rs):
                    pieces,holes=audit(r,j%2,seen)
                    if j%2==0:
                        p,h=pieces,holes
                    else:
                        assert all(p[k]==pieces[k] for k in p.keys()&pieces.keys())
                        m=min(len(h),len(holes))
                        assert h[:m]==holes[:m]
                rows.append([len(r['finite']) for r in rs])
                perf.append(dict(cpu=g['ticks']/100,diff=g['diverged'],rss=max(r['rss'] for r in rs),
                                 arm_cpu=[sum(r['ticks'] for r in rs[a::2])/100 for a in range(2)]))
    assert n==len(rows)
    return np.array(rows).reshape(n,20,2),perf


def decisions(train):
    assert train.shape[1:]==(16,2)
    d=train[:,:,1]-train[:,:,0]
    return [(d[:,:k].sum(axis=1)<0) for k in (4,16)] + [
        (d[:,list(combinations(range(16),4))].sum(axis=2)<0).mean(axis=1)]


def evaluate(c):
    n=len(c)
    a,b,q=decisions(c[:,:16])
    base=c[:,16:,0]
    alt=c[:,16:,1]
    d=alt-base
    pick4=base+a[:,None]*d
    pick16=base+b[:,None]*d
    ids=np.random.default_rng(139).integers(n,size=(10000,n))
    def delta(x):
        means=x.mean(axis=1)
        return [float(x.mean()),*np.percentile(means[ids].mean(axis=1),[2.5,97.5]).tolist()]
    def desc(x):
        return dict(mean=float(x.mean()),left=int((x<=13).sum()),
                    dist=dict(sorted(Counter(x.flatten().tolist()).items())),
                    vs_base=delta(x-base),vs_plain=delta(x-alt))
    return dict(base=desc(base),plain=desc(alt),four=desc(pick4),sixteen=desc(pick16),
                primary=delta(pick16-pick4),vs_all_four=delta(pick16-base-q[:,None]*d),
                changes=int((a!=b).sum()),selected=[int(a.sum()),int(b.sum())],
                by_entry=[[i,*(c[i,:k,1].sum().item()-c[i,:k,0].sum().item() for k in (4,16)),
                           q[i],float(d[i].mean()),float((pick16[i]-pick4[i]).mean())] for i in range(n)])


if __name__=='__main__':
    n=int(sys.argv[1])
    c,perf=collect(n)
    cpu=sum(r['cpu'] for r in perf)
    diff=sum(r['diff'] for r in perf)
    print(cpu,diff,flush=True)
    if sys.argv[2]=='pilot':
        assert n==4 and cpu<=600 and diff
        sys.exit()
    result=evaluate(c)
    print(result)
    result.update(perf=perf,costs=c.tolist())
    path=DATA/'results.json'
    s=json.dumps(result,indent=2)+'\n'
    if sys.argv[2]=='write':
        path.write_text(s)
    else:
        assert path.read_text()==s

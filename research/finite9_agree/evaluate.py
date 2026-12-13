"""Run frozen weights on full natural nine-line races from untouched sources."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import gzip
import math
from collect import DATA, cross

ARMS=('S','C','once','repeat')


def source(i):
    return dict(seed=14917001001+i,stage=(0,10,40,60)[i%4])


def policy():
    fit=json.loads((DATA/'fit.json').read_text())
    return {k:fit[k] for k in ('weights','threshold')}


def request(i,roll,fit):
    return dict(source(i),roll=[t['inputs'] for t in roll],agreement=fit)


def validate(row,fit):
    i=row['i']
    assert row['request']==request(i,row['roll'],fit)
    g=row['game']
    assert g['entry']['garbage']==9 and g['entry']['spawned']-9>=source(i)['stage']
    ds=g['decisions']
    for cmp in g['comparisons']:
        s,c=cmp['ids']
        assert ds[s]['before']==ds[c]['before'] and not ds[s]['cover'] and ds[c]['cover']
        assert ds[s]['placement']!=ds[c]['placement']
        delta=sum(w*(y-x) for w,x,y in zip(fit['weights'],cmp['s']['x'],cmp['c']['x'],strict=True))
        assert math.isclose(delta,cmp['delta'],abs_tol=1e-10)
        assert cmp['choose_c']==(delta<=-fit['threshold'])
        for k in ('s','c'):
            assert len(cmp[k]['costs'])==8 and sum(cmp[k]['costs'])/8==cmp[k]['x'][5]
    pieces,holes={},{}
    for a in ARMS:
        r=g['arms'][a]
        rem=9
        seen=g['entry']['revealed']
        cells=sum(c!='.' for row in g['entry']['board_bottom_up'][9:] for c in row)
        assert ds[r['turns'][0]['id']]['before']==g['entry']
        used=0
        for t in r['turns']:
            d=ds[t['id']]
            obs=d['before']
            assert obs['garbage']==rem and obs['revealed']==seen
            cross.check_obs(obs,pieces,holes)
            if a in ('S','C') or (a=='once' and used):
                assert d['cover']==(a=='C') and t['comparison'] is None and not t['proposals']
            else:
                s,c=t['proposals']
                assert ds[s]['before']==ds[c]['before']==obs
                assert not ds[s]['cover'] and ds[c]['cover']
                if ds[s]['placement']==ds[c]['placement']:
                    assert t['comparison'] is None and t['id']==s
                else:
                    j=t['comparison']
                    cmp=g['comparisons'][j]
                    assert cmp['ids']==[s,c] and t['id']==(c if cmp['choose_c'] else s)
                    used+=1
            assert t['inputs'][-1]=='HD'
            assert d['placement']['use_hold']==(t['inputs'][0]=='Hold')
            empty=d['placement']['use_hold'] and obs['hold'] is None
            assert bool(t['after_empty_hold'])==empty
            if empty:
                after=t['after_empty_hold']
                assert after['revealed']==seen+1 and after['hold']==obs['current_and_next_five'][0]
                cross.check_obs(after,pieces,holes)
            seen+=1+int(empty)
            rem-=t['dug']
            cells+=4-t['dug']-10*(t['lines']-t['dug'])
            assert cells==t['cells']
        assert rem==0 and r['exit']['garbage']==0 and r['exit']['revealed']==seen
        assert r['live_exit']['garbage']==sum(t['live_added'] for t in r['turns'])
        for k in ('exit','live_exit'):
            cross.check_obs(r[k],pieces,holes)
        if a in ('once','repeat') and all(t['comparison'] is None or
                not g['comparisons'][t['comparison']]['choose_c'] for t in r['turns']):
            assert [t['inputs'] for t in r['turns']]==[t['inputs'] for t in g['arms']['S']['turns']]


def batch(lo,fit):
    start=cross.cpu()
    ids=range(lo,lo+4)
    with ThreadPoolExecutor(4) as pool:
        rolls=list(pool.map(cross.call,map(source,ids)))
        reqs=[request(i,r[0],fit) for i,r in zip(ids,rolls)]
        games=list(pool.map(cross.call,reqs))
    rows=[]
    for i,(roll,ticks),q,g in zip(ids,rolls,reqs,games):
        r=dict(i=i,request=q,roll=roll,roll_ticks=ticks,game=g)
        validate(r,fit)
        rows.append(r)
    with gzip.open(DATA/f'test{lo}.jsonl.gz','wt') as f:
        for r in rows: print(json.dumps(r),file=f)
    elapsed=cross.cpu()-start
    print(lo,elapsed,flush=True)
    return elapsed


if __name__=='__main__':
    fit=policy()
    total=batch(0,fit)
    end=32 if total<100 else 24 if total<160 else 12
    for lo in range(4,end,4):
        if total>=800: break
        total+=batch(lo,fit)

"""Verify two unseen-source crossovers with caching off and a baseline path replay."""
from trial import DATA, ARMS, call, validate
import gzip
import json


def signature(d):
    return (d['before'],d['cover'],d['placement'],d['nodes'],d['trace'])


def trajectory(g,w,a):
    seq=g['prefix']+w[a]['turns']
    return [(signature(g['decisions'][t['id']]),{k:v for k,v in t.items() if k!='id'}) for t in seq]


def check(row):
    i,g=row['i'],row['game']
    req=dict(row['request'],no_cache=True,cross_worlds=row['request']['cross_worlds'][:1])
    replay=call(req)
    for a in ARMS:
        assert trajectory(g,g['worlds'][0],a)==trajectory(replay,replay['worlds'][0],a)
        for k in ['exit','live_exit']:
            assert g['worlds'][0][a][k]==replay['worlds'][0][a][k]
    print(i,'uncached four-arm replay OK',flush=True)
    # With a zero-length prefix the separate, original full-race harness
    # can reproduce the native policy paths for this same conditional seed.
    if not g['prefix']:
        for a in ('SS','CC'):
            params=dict(row['request'])
            params.update(world=params.pop('cross_worlds')[0], finite_only=True,arm='screen')
            if a=='CC':
                params['cover']='all'
            result=call(params)
            path=trajectory(g,g['worlds'][0],a)
            assert len(path)==len(result['finite'])
            for (decision,turn),reference in zip(path,result['finite']):
                assert decision[0]==reference['before'] and decision[3]==reference['nodes']
                for key in ('inputs','after_empty_hold','dug','lines'):
                    assert turn[key]==reference[key]
                assert turn['cells']==reference['ordinary_cells_after']
            print(i,a,'standalone replay OK',flush=True)


if __name__=='__main__':
    with gzip.open(DATA/'batch0.jsonl.gz') as f:
        pilot=list(map(json.loads,f))
    for row in pilot[:2]:
        validate(row)
        check(row)

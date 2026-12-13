"""Fresh legal suffixes on the same 32 observations. Score exits in the live simulator."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import sys

from trial import HERE, cpu, call, request, source

ARMS = ('screen', 'all')


def old(lo):
    with gzip.open(HERE/f'data/batch{lo}.jsonl.gz') as f:
        return list(map(json.loads, f))


def req(r, j, a):
    q = request(r['i'], r['roll'], j, a)
    q.update(world=14427001001+4*r['i']+j, finite_only=False)
    return q


def validate(r, pairs, finite_only=False):
    assert r['source'] == source(r['i']) and len(pairs) in ((1,2,4) if finite_only else (4,))
    observations = {}
    for pair in pairs:
        pieces, holes = {}, {}
        for a in ARMS:
            g = pair[a]
            ref = r['pairs'][0][a]
            assert g['entry'] == ref['entry'] == g['finite'][0]['before']
            assert g['finite'][0]['inputs'] == ref['finite'][0]['inputs']
            if a=='all':
                assert g['cover'][0]==ref['cover'][0] and len(g['cover'])==len(g['finite'])
            if not finite_only:
                assert g["exit"]==g["continuation"][0]["before"]
            assert len(g['added'])==len(g['finite']) and sum(g['added'])==g['exit']['garbage']
            for segment in (("finite",) if finite_only else ("finite","continuation")):
                dug = 0
                for t in g[segment]:
                    before=t['before']
                    key = (a,segment,json.dumps(before,sort_keys=True))
                    assert observations.setdefault(key,t['inputs'])==t['inputs']
                    if segment=='finite':
                        assert not t['added'] and before['garbage']==9-dug
                    else:
                        assert before['spawned']-before['garbage']==g['entry']['spawned']+dug
                    assert bool(t['after_empty_hold']) == (before['hold'] is None and t['inputs'][0]=='Hold')
                    for v in (before,t['after_empty_hold']):
                        if v is None:
                            continue
                        q=v['current_and_next_five']
                        phase=v['revealed']%7
                        assert len(q)==6
                        assert 127-sum(1<<'IOTSZJL'.index(p) for p in q[6-phase:])==v['bag_mask']
                        for j,p in enumerate(q,v['revealed']-6):
                            assert pieces.setdefault(j,p)==p
                        for j,row in enumerate(v['board_bottom_up'][:v['garbage']][::-1],
                                               v['spawned']-v['garbage']):
                            h=row.index('.')
                            assert holes.setdefault(j,h)==h
                    dug+=t['dug']
                assert dug==(9 if segment=='finite' else 10)
        assert all(holes[j]!=holes[j-1] for j in holes if j-1 in holes)


def batch(lo, pool):
    rows=old(lo)
    work=[req(r,j,a) for r in rows for j in range(4) for a in ARMS]
    games=iter(list(pool.map(call,work)))
    with gzip.open(HERE/f'data/repeat{lo}.jsonl.gz','wt') as f:
        for r in rows:
            pairs=[{a:next(games) for a in ARMS} for j in range(4)]
            validate(r,pairs)
            print(json.dumps(dict(i=r['i'],pairs=pairs)),file=f)


if __name__=='__main__':
    start=cpu()
    with ThreadPoolExecutor(4) as pool:
        for lo in range(0,4 if sys.argv[1:]==['pilot'] else 32,4):
            if cpu()-start>=1050:
                raise SystemExit('CPU stop')
            batch(lo,pool)
            elapsed=cpu()-start
            print(lo,'cumulative CPU',elapsed,flush=True)
            if lo==0 and elapsed>=150 and sys.argv[1:]!=['pilot']:
                raise SystemExit('pilot stop')

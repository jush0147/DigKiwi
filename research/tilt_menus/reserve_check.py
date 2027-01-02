"""Reconstruct both masks independently on the expanded trajectories."""
from pathlib import Path
import numpy as np
import json, gzip, sys, csv
from records import games, emit
from envelope import compile_game, bits
sys.path.insert(0,'../hidden_price')
from validate import words


def verify(z, fast, ref, o):
    g, keys, h = compile_game(z['items'])
    p, _, _ = g.responses(1, 1)
    lookup = sorted(words(o))
    indices = [100*lookup.index(w)+10*r+s for w,r,s in g.worlds]
    def expand(mask):
        return sum(1 << indices[i] for i in bits(mask))
    answers = {m:(v,int(y,16),int(u,16)) for m,v,y,u in fast['rows']}
    assert sorted(answers) == keys == ref['keys']
    values, ok, union = {}, {}, {}
    for m, node in zip(keys, h):
        values[m], ok[m] = p(node)
        union[m] = g.support[node]
        assert answers[m] == (values[m], expand(ok[m]), expand(union[m])), (z['i'], z['t'], m)
    if not keys:
        assert not fast['kept']
        return dict(opt=0, scalar=0, size=0, extra=0, multi=0, warning=0)
    keep = fast['kept']
    for m in keys:
        assert m in keep or any(
            values[m] + min(values[m], g.mass(union[m] & ~ok[j])) <= values[j] for j in keep)
    a = ref['two']['opt'].bit_count()
    scalar = sum(2*v > max(values.values()) for v in values.values())
    assert a <= len(keep) <= scalar
    return dict(opt=a, scalar=scalar, size=len(keep), extra=len(keep)-a, multi=int(a>1),
                warning=int(len(keep)>1))


if __name__ == '__main__':
    d = Path(sys.argv[1])
    prices = map(json.loads,gzip.open(d/'scores.jsonl.gz'))
    fast = map(json.loads,open(d/'fast'))
    times, rows = [], []
    with gzip.GzipFile(str(d/'reserve.jsonl.gz'),'wb',mtime=0,compresslevel=6) as out:
        for i,end,obs,queries in games():
            for q in queries:
                x, a, z = next(fast), next(prices), json.loads(next(sys.stdin))
                assert x['i']==a['i']==z['i']==i and x['t']==a['t']==z['t']==q['t']
                t = q['t']
                times.append(dict(i=i,t=t,ms=x.pop('ms')))
                stats = verify(z, x, a, obs[t][0])
                rows.append(dict(i=i,t=t,**stats))
                out.write((json.dumps(dict(**x,**stats),separators=(',',':'))+'\n').encode())
    assert next(prices,None) is next(fast,None) is None and not sys.stdin.read().strip()
    emit(d/'reserve_ms.csv',times)
    ref = list(csv.DictReader(open('results/reserve_ms.csv' if d.name!='results' else d/'reserve_ms.csv')))
    assert [(int(r['i']),int(r['t'])) for r in ref] == [(v['i'],v['t']) for v in rows]
    x = np.array([float(r['ms']) for r in ref])
    def count(k):
        nonzero = [z for z in rows if z[k]]
        return dict(total=sum(z[k] for z in rows), windows=len(nonzero),
                    starts=len({z['i'] for z in nonzero}))
    print(json.dumps(dict(counts={k:count(k) for k in stats},
                          larger=[[z['i'],z['t'],z['extra']] for z in rows if z['extra']],
                          timing=dict(sum=x.sum(), quantiles=np.quantile(x,[.5,.95,.99,1]).tolist(),
                                      over250=int(sum(x>250)), perGame=x.sum()/128)),indent=2))

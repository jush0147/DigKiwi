"""Preregistered per-game analysis. Never treat windows within a game as IID."""
import csv, json, sys, gzip
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.stats import binomtest
from records import games, emit
from menus import BOXES

out = Path(sys.argv[1])
prices = map(json.loads, gzip.open(out/'scores.jsonl.gz'))
times = csv.DictReader(open('results/bench.csv'))
starts, windows = [], []
events = ['rankGap', 'pairGap', 'fixedGap', 'prefixLoss', 'multi', 'unknown']
counts = ['opt', 'optHigh', 'rank', 'pair', 'fixed', 'extra', 'extraHigh']
ms = ['pathsMs', 'solveMs', 'totalMs']


def flatten(v, n):
    if v is None:
        return dict(opt=1, optHigh=n, rank=1, pair=1, fixed=1, extra=0, extraHigh=n-1,
                    **{k: int(k == 'unknown') for k in events})
    a, r, p, f = [v[k].bit_count() if v else 0 for k in counts if k in ('opt','rank','pair','fixed')]
    return dict(opt=a, optHigh=a, rank=r, pair=p, fixed=f, extra=r-a, extraHigh=r-a,
                rankGap=int(r>a), pairGap=int(p>a), fixedGap=int(f>a),
                prefixLoss=int(bool(v and v['loss'])), multi=int(a>1), unknown=0)


for i, end, tape, trials in games():
    start = len(windows)
    for t in trials:
        z, tm = next(prices), next(times)
        assert (i, t['t']) == (z['i'], z['t']) == (int(tm['i']), int(tm['t']))
        n = len(t['head'])
        row = {k: z[k] for k in ('i','t','g','paths','entries','worlds','nodes')}
        row.update(moves=n, viable=int(n>0), pathsMs=float(tm['pathsMs']), solveMs=float(tm['solveMs']))
        row['totalMs'] = row['pathsMs'] + row['solveMs']
        for name in BOXES:
            row.update({name+'_'+k: v for k, v in flatten(z[name], n).items()})
        windows.append(row)
    local = windows[start:]
    score = end['pieces'] if end['status'] == 'finish' else 241
    starts.append(dict(i=i, seed=end['seed'], status=end['status'], score=score, queries=len(local),
                       **{k: sum(z[k] for z in local) for k in list(windows[0])[3:]}))
assert next(prices, None) is next(times, None) is None
emit(out/'windows.csv', windows)
emit(out/'starts.csv', starts)
N = len(starts)
idx = np.random.default_rng(452440).integers(N, size=(10000,N))


def arr(k, rows=starts):
    return np.array([r[k] for r in rows])


def rate(x):
    n = int(sum(x > 0))
    return dict(count=int(sum(x)), starts=n, ci=list(binomtest(n, N).proportion_ci()))


def dist(x):
    return dict(sum=float(sum(x)), mean=float(x.mean()),
                q=np.quantile(x, [.5,.95,.99,1]).tolist(), over250=int(sum(x>250)))


def report(name):
    v = lambda k: arr(name+'_'+k)
    s = {k: rate(v(k)) for k in events}
    s['rankGapUpper'] = rate(v('rankGap')+v('unknown'))
    s['slots'] = {k: int(sum(v(k))) for k in counts}
    for key in ('opt','optHigh','extra','extraHigh'):
        d = arr('moves') if key.startswith('opt') else np.ones(N)
        x = v(key)
        ratio = x[idx].sum(1)/d[idx].sum(1)
        s[key] = dict(estimate=sum(x)/sum(d), ci=np.quantile(ratio,[.025,.975]).tolist())
    s['hist'] = dict(Counter(r[name+'_opt'] for r in windows if r['moves'] and not r[name+'_unknown']))
    return s


scores = arr('score')
wide = dict(mean=scores.mean(), median=np.median(scores), best=int(scores.min()),
            failures=int(sum(scores>240)), zero95=1-.05**(1/N),
            hits={k:rate(scores<=k) for k in (175,170,165,159,156)})
baseline = 250*np.minimum(scores, 240).mean()
serial = baseline + arr('totalMs').mean()
print(json.dumps(dict(starts=N, queries=len(windows), paths=int(sum(arr('paths'))),
                      viable=rate(arr('viable')), moves=int(sum(arr('moves'))), wide=wide,
                      menus={b:report(b) for b in BOXES},
                      timing={k:dict(window=dist(arr(k,windows)), game=dist(arr(k))) for k in ms},
                      baselineMs=baseline, serialMs=serial, baselinePerHour=3600000/baseline,
                      serialPerHour=3600000/serial), indent=2))

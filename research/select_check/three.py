"""three.py DIR..     The registered reading of the 6,048 new openings: DIR holds net.jsonl, sel.jsonl and wide.jsonl, one finished game a line, paired by opening."""
import sys, json, numpy as np
G = {k: {} for k in ('net', 'sel', 'wide')}; bad = 0
for d in sys.argv[1:]:
    for k in G:
        for l in open(f'{d}/{k}.jsonl'):
            try: r = json.loads(l)
            except ValueError: bad += 1; continue
            assert r['seed'] not in G[k]; G[k][r['seed']] = r
every = set().union(*G.values()); K = sorted(s for s in every if all(s in g and g[s]['status'] == 'finish' for g in G.values())); n = len(K); r = np.random.default_rng(1); pick = [r.integers(0, n, n) for _ in range(20000)]
print(f'{len(sys.argv) - 1} parts, {len(every)} openings, {n} finished by all three ({bad} unreadable lines); not finished: ' + ', '.join(f"{k} {sum(x['status'] != 'finish' for x in g.values())}" for k, g in G.items()))
P = {k: np.array([g[s]['pieces'] for s in K]) for k, g in G.items()}; E = {k: np.exp(-.25 * (x - 183.)) for k, x in P.items()}
for a, b, q, what in (('wide', 'net', 1.25, 'MAIN, 97.5%'), ('sel', 'wide', 2.5, 'the clue, 95%'), ('sel', 'net', 2.5, 'described, 95%')):
    d = P[a] - P[b]; m = [d[i].mean() for i in pick]; w = [E[a][i].mean() / E[b][i].mean() for i in pick]
    print(f'{a} minus {b} ({what}): {d.mean():+.3f} pieces [{np.percentile(m, q):+.3f}, {np.percentile(m, 100 - q):+.3f}]; good games {E[a].mean() / E[b].mean():.3f} times [{np.percentile(w, q):.3f}, {np.percentile(w, 100 - q):.3f}]; fewer {(d < 0).sum()}, equal {(d == 0).sum()}, more {(d > 0).sum()}')
for k, x in P.items(): print(f'  {k:5} mean {x.mean():.3f}, spread {x.std(ddof=1):.2f}, least {x.min()}; ' + ', '.join(f'<={t}: {(x <= t).sum()}' for t in (180, 175, 170, 166, 165)))

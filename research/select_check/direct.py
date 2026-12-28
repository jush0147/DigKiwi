"""direct.py games.csv.gz FILE.jsonl..     The registered direct comparison: pieces of `sel_v2` minus the installed player, on the same openings."""
import sys, csv, gzip, json, numpy as np
S = {r['seed']: r for r in csv.DictReader(gzip.open(sys.argv[1], 'rt'))}; G = {}; lines = bad = 0
for f in sys.argv[2:]:
    for l in open(f):
        lines += 1
        try: r = json.loads(l)
        except ValueError: bad += 1; continue
        assert r['seed'] not in G and r['strategy'] == 'wide_v2'; G[r['seed']] = r
print(f"{len(sys.argv) - 2} files, {lines} lines ({bad} unreadable), {len(G)} games of the installed player, {len(S)} openings played by the others; in both {len(S.keys() & G.keys())}; not finished {sum(r['status'] != 'finish' for r in G.values())}")
K = [s for s in S if s in G and G[s]['status'] == 'finish' and S[s]['base_topout'] == S[s]['sel_topout'] == '0']; n = len(K); g = np.random.default_rng(1); pick = [g.integers(0, n, n) for _ in range(20000)]
net = np.array([G[s]['pieces'] for s in K]); fun, sel = [np.array([int(S[s][k + '_locks']) for s in K]) for k in ('base', 'sel')]
for name, d in (('sel_v2 minus installed', sel - net), ('fun_base minus installed', fun - net)):
    m = np.array([d[i].mean() for i in pick]); h = n // 2
    print(f'{name}: {d.mean():+.3f} pieces a game [{np.percentile(m, 2.5):+.3f}, {np.percentile(m, 97.5):+.3f}], standard error {d.std(ddof=1) / n ** .5:.3f}; fewer {(d < 0).sum()}, equal {(d == 0).sum()}, more {(d > 0).sum()}; halves {d[:h].mean():+.3f}, {d[h:].mean():+.3f}')
for name, x in (('installed', net), ('fun_base', fun), ('sel_v2', sel)): print(f'  {name:9} mean {x.mean():.3f}, spread {x.std(ddof=1):.2f}, least {x.min()}; ' + ', '.join(f'<={t}: {(x <= t).sum()}' for t in (180, 175, 170, 166, 165)))

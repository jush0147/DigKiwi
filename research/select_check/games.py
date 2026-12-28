"""games.py FILE..     The registered reading of the real games of #284: pieces of `sel_v2` minus `fun_base`, paired by opening. From Neon's `selective_bench`."""
import sys, csv, numpy as np
R = [r for f in sys.argv[1:] for r in csv.DictReader(open(f)) if None not in r.values()]; seeds = [r['seed'] for r in R]; assert len(set(seeds)) == len(seeds)
out = [sum(r[k + '_topout'] != '0' for r in R) for k in ('base', 'sel')]; K = [r for r in R if r['base_topout'] == r['sel_topout'] == '0']
a, b = [np.array([int(r[k + '_locks']) for r in K]) for k in ('base', 'sel')]; d = b - a; n = len(d); g = np.random.default_rng(1); m = np.array([d[g.integers(0, n, n)].mean() for _ in range(20000)])
print(f'{len(files := sys.argv[1:])} files, {len(R)} pairs, topped out base {out[0]}, sel_v2 {out[1]}; {n} pairs count')
print(f'sel_v2 minus fun_base: {d.mean():+.3f} pieces a game [{np.percentile(m, 2.5):+.3f}, {np.percentile(m, 97.5):+.3f}], standard error {d.std(ddof=1) / n ** .5:.3f}; fewer {(d < 0).sum()}, equal {(d == 0).sum()}, more {(d > 0).sum()}')
for name, x, k in (('fun_base', a, 'base'), ('sel_v2', b, 'sel')):
    locks = x.sum(); over = sum(int(r[k + '_over250']) for r in K); ms = [float(r[k + '_mean_ms']) for r in K]
    print(f'  {name:8} mean {x.mean():.3f}, spread {x.std(ddof=1):.2f}, least {x.min()}; ' + ', '.join(f'<={t}: {(x <= t).sum()}' for t in (180, 175, 170, 166, 165)) + f'; {np.mean(ms):.0f} ms a lock, over 250 ms {over / locks:.2%}')
print(f"  trials on {sum(int(r['sel_triggers']) for r in K) / b.sum():.1%} of the locks, another lock on {sum(int(r['sel_switches']) for r in K) / b.sum():.1%}")
h = n // 2; print(f'  halves {d[:h].mean():+.3f}, {d[h:].mean():+.3f}')

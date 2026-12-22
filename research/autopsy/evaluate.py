"""Frozen evaluation. Usage: python3 evaluate.py DIR   with *.csv from the autopsy program"""
import glob, sys
import numpy as np
rng = np.random.default_rng(0)
seeds = [l.strip() for l in open(__file__.replace('evaluate.py', 'seeds.txt'))]
names = ['V2 Wide', 'rollouts', 'dice', 'even', 'x4', 'x16', 'x64', 'beams', 'x16 beams', 'x16 deeper', 'x16 beams margin', 'x16 narrow leaf', 'x16 residual leaf']
rows, walk = {s: [] for s in seeds}, {}
for f in sorted(glob.glob(f'{sys.argv[1]}/*.csv')):
    for l in open(f):
        r = l.strip().split(',')
        if r[1] == 'end':
            assert r[0] not in walk
            walk[r[0]] = [int(x) for x in r[2:]]
        else:
            picks = [int(x) for x in r[7].split()]
            gain = np.array([[float(y) for y in x.split(':')] for x in r[8].split()])
            assert len(picks) == len(names) and picks[0] == 0 and float(r[2]) >= .3
            rows[r[0]].append((picks, gain))
assert set(walk) == set(seeds)
t = np.array(list(walk.values())).sum(0)
n = sum(map(len, rows.values()))
print(f'{len(walk)} seeds, {t[0]} boards, {n} large mistakes ({n / t[0]:.1%}), {t[2] / t[1]:.4f} rows per lock, {t[3]} resets')
draws = np.r_[[np.arange(len(seeds))], rng.integers(len(seeds), size=(10000, len(seeds)))]
size = np.array([len(rows[s]) for s in seeds], float)
def mean(f):
    v = np.array([sum(f(p, g) for p, g in rows[s]) for s in seeds], float)
    return v[draws].sum(1) / size[draws].sum(1)
def ci(v):
    return v[0], *np.percentile(v[1:], [2.5, 97.5])
gain = {k: mean(lambda p, g: g[p[i], 1]) for i, k in enumerate(names)}
half = {k: mean(lambda p, g: g[p[i], 0]) for i, k in enumerate(names)}
base = gain['rollouts']
sound = ci(base)[1] > 0
print('premise:', 'large mistakes are real' if sound else 'NOT confirmed, no attribution')
print(f'{"rows per board":18s} {"changed":>8s} {"as rollouts":>12s} {"gain, 20 locks":>26s} {"10 locks":>9s}  share of rollouts')
fixes = []
for i, k in enumerate(names[1:], 1):
    a, lo, hi = ci(gain[k])
    changed, same = mean(lambda p, g: p[i] != 0)[0], mean(lambda p, g: p[i] == p[1])[0]
    s, sl, sh = ci(gain[k] / base)
    ok = bool(sound and i > 1 and lo > 0 and s >= 1 / 3)
    fixes += [k] * ok
    print(f'{k:18s} {changed:8.1%} {same:12.1%}    {a:+.4f} [{lo:+.4f}, {hi:+.4f}]   {half[k][0]:+.4f}  {s:.0%} [{sl:.0%}, {sh:.0%}]' + (' fixes them' if ok else ''))
print('beyond x16 alone')
for k in names[8:]:
    a, lo, hi = ci(gain[k] - gain['x16'])
    print(f'  {k:18s} {a:+.4f} [{lo:+.4f}, {hi:+.4f}]' + (' adds something' if sound and lo > 0 else ''))
if sound and not fixes:
    print('nothing tried fixes these mistakes')

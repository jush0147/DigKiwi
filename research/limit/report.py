"""report.py     Every number of README.md from results/. 95% by whole starts (short games) or whole games."""
import os, random
H = os.path.dirname(os.path.abspath(__file__)); R = H + '/results/'; S = H + '/../ties/strict/results/'
rows = lambda f: [l.strip().split(',') for l in open(f)]
def ci(v, f=lambda z: sum(z) / len(z)):
    random.seed(1); b = sorted(f(random.choices(v, k=len(v))) for _ in range(4000)); return f'{f(v):.3f} [{b[100]:.3f}, {b[3899]:.3f}]'
mean = lambda z: sum(z) / len(z)
for h in '56':
    if not os.path.exists(R + f'dual{h}.csv'): continue
    best = {p[0]: (float(p[2]), float(p[3])) for p in rows(S + f'best{h}.csv') if p[3] != '-'}; d = {}
    for p in rows(R + f'dual{h}.csv'):
        if p[1] != '-': d.setdefault(p[0][:6], []).append((float(p[1]), float(p[2])))
    x = [(best[i][1] - best[i][0], mean([b for _, b in v]) - best[i][0]) for i, v in d.items() if len(v) == 10 and i in best]
    assert all(abs(v[0][0] - best[i][0]) < 1e-5 for i, v in d.items() if i in best)
    print(f'{h} holes, exact judge, every path: {len(x)} starts, {10 * len(x)} games. best legal - known {ci([a for a, _ in x])}; bound - known {ci([b for _, b in x])}; still missing {ci([a - b for a, b in x])}; share {ci(x, lambda z: sum(b for _, b in z) / sum(a for a, _ in z))}')
def fair(f, key, pick):
    o = {}
    for p in rows(R + 'dev/' + f): o.setdefault(key(p), {})[p[pick]] = float(p[pick + 2])
    return o
print('whole games, width 20, development seeds: pieces with the luck off, mean and games')
for name, f, key, s in (('garbage hidden, drawn futures', 'D20', lambda p: p[1], 3), ('garbage hidden, 7 futures', 'hidden-W7-w20', lambda p: p[1], 3), ('all holes shown', 'O20', lambda p: p[1], 3), ('all holes shown, fee and judge', 'scan', lambda p: p[0] + ' ' + p[1], 3), ('several judges', 'mix', lambda p: p[0], 2)):
    for k, v in fair(f, key, s).items(): print(f'  {name:32} {k:28} {mean(list(v.values())):.1f}  {len(v)}')
P = rows(R + 'real.csv')
for w, name in (('60', 'paths of the penalized search'), ('1', 'paths of the legal player itself')):
    x = [(float(p[2]), float(p[3]), float(p[6])) for p in P if p[0] == w]
    if x: print(f'{name}: {len(x)} games; pieces {ci([a for a, _, _ in x])}; own price {ci([b for _, b, _ in x])}; priced by playing on {ci([c for *_, c in x])}; difference {ci([c - b for _, b, c in x])}')

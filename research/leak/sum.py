"""sum.py WALK QUESTIONS PRICES NAMES..     Mean locks lost for each game, summed over the positions of the walk, for the player itself and for each player asked about the same positions. 95%: starts drawn again. Positions without a price are left out and counted."""
import sys, random, collections, statistics as S
walk, ask, price, *names = sys.argv[1:]; random.seed(1); where = {}; best = {}; cost = {}; extra = {}
A = [l.split() for l in open(ask)]; P = {l.split()[0]: l.split()[2:-1] for l in open(price)}
for a in A:
    k = tuple(a[1:9]); p = P.get(a[0]); where[k] = a[0]
    if not p or p[0] == '-': continue
    best[k] = float(p[0]); m = a[9:]; cost[k] = {x: float(y) - best[k] for x, y in zip(m, p[1:1 + len(m)])}; extra[k] = {x[0]: float(x[2:]) - best[k] for x in p[1 + len(m):]}
n = 1 + len(names); L = [collections.defaultdict(float) for _ in range(n + 2)]; games = collections.defaultdict(set); lost = set(); hits = [0] * (n + 2); diff = [0] * n; at = collections.defaultdict(float); steps = 0
for l in open(walk):
    a = l.split(); k = tuple(a[1:9]); b = a[1]; games[b].add(a[0]); steps += 1
    if k not in cost: lost.add((a[0], a[4])); continue
    x = [cost[k][m] for m in a[9:9 + n]] + ([extra[k]['F'], extra[k]['W']] if extra[k] else [0, 0])
    for i, y in enumerate(x): L[i][b] += y; hits[i] += y > 1e-7
    for i in range(n): diff[i] += a[9 + i] != a[9]
    at[int(a[4])] += x[0]
B = sorted(games); N = {b: len(games[b]) for b in B}; g = sum(N.values())
def ci(f): v = sorted(S.mean(f[b] for b in random.choices(B, k=len(B))) for _ in range(4000)); return f'[{v[100]:+.4f}, {v[3899]:+.4f}]'
print(f'{len(B)} starts, {g} games, {steps} locks, {len(lost)} locks without a price')
base = {b: L[0][b] / N[b] for b in B}
for i, name in enumerate(['itself', *names, 'full solve, takes all as known (F)', 'full solve, most often fastest (W)']):
    v = {b: L[i][b] / N[b] for b in B}; d = {b: v[b] - base[b] for b in B}; w = diff[i] if i < n else 0
    print(f'{name:44s} loses {S.mean(v.values()):.4f} {ci(v)}   against itself {S.mean(d.values()):+.4f} {ci(d)}   locks that lose {hits[i]}, other move {w}')
print('by lock:', ' '.join(f'{t}:{x / g:.4f}' for t, x in sorted(at.items())))
top = sorted(base.items(), key=lambda x: -x[1])[:12]; print('starts that lose most:', ' '.join(f'{b}:{x:.2f}' for b, x in top))

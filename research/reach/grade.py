"""grade.py FILES     The registered reading of README.md. Lines of `reach`. For every board the first half of the futures chooses a lock and the second half scores it, and the other way round."""
import sys, numpy as np
B = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.rstrip('\n').split(',')
        if len(v) == 6 and l.endswith('\n'): B.setdefault((f, int(v[0]), int(v[1])), []).append((int(v[3]), float(v[4]), np.array(v[5].split(), int) < 99))
LOCKS = {16: 7, 12: 6, 9: 9}      # locks of the last sixteen rows that each stop stands for, the last five left out: by then nearly all is seen
rng = np.random.default_rng(1); full = max(len(x[2]) for b in B.values() for x in b); H = full // 2; B = {k: b for k, b in B.items() if len(b) > 1 and all(len(x[2]) == full for x in b) or len(b) == 1 and len(b[0][2]) == full // 4}
def choose(b, half, c, n):
    """The lock that makes the target most often in n futures of this half, if it leads the player's own by more than c standard errors."""
    own = b[0][2][half][:n]; best = max(range(len(b)), key=lambda i: (b[i][2][half][:n].sum(), -i)); d = b[best][2][half][:n].astype(int) - own; return best if best and d.sum() > c * np.sqrt((d * d).sum()) else 0
halves = (slice(0, H), slice(H, 2 * H))
def table(c, n):
    out = {}
    for k, b in B.items():
        if len(b) == 1: p = b[0][2].mean(); out[k] = (p, p, 0); continue
        i = [choose(b, h, c, n) for h in halves]; own = b[0][2].mean(); out[k] = (own, np.mean([b[i[0]][2][halves[1]].mean(), b[i[1]][2][halves[0]].mean()]), np.mean([x > 0 for x in i]))
    return out
ids = sorted({k[:2] for k in B}); at = {o: i for i, o in enumerate(ids)}; D = rng.multinomial(len(ids), np.ones(len(ids)) / len(ids), 10000); R = sorted(LOCKS, reverse=True)
def read(c, n, show):
    t = table(c, n); X = np.zeros((len(ids), len(R), 3))
    for k, v in t.items(): X[at[k[:2]], R.index(k[2])] += v
    s = X.sum(0); g = s[:, 1] / s[:, 0]; S = np.einsum('to,ojk->tjk', D, X); G = S[:, :, 1] / S[:, :, 0]; L = np.array([LOCKS[r] for r in R]); total, T = np.exp((L * np.log(g)).sum()), np.exp((L * np.log(G)).sum(1)); q = lambda v: '[%.3f, %.3f]' % tuple(np.percentile(v, [2.5, 97.5]))
    if show:
        for j, r in enumerate(R): m = sum(k[2] == r for k in t); print(f'  {r} rows left: {m} boards, in time {s[j, 0] / m:.1%}, other lock {s[j, 2] / m:.1%}, one better lock x{g[j]:.4f} {q(G[:, j])}')
    return total, T, q(T)
print(f'{len(ids)} openings, {len(B)} boards, {sum(len(b) > 1 for b in B.values())} with a choice, {full} futures a lock')
total, T, span = read(1, H, True); print(f'MAIN: all of the last sixteen rows, choosing by {H} futures: x{total:.3f} {span}   ' + ('go on' if np.percentile(T, 2.5) > 1.1 else 'stop'))
for c, n in ((0, H), (2, H), (1, H // 2), (1, H // 4)): total, T, span = read(c, n, False); print(f'lead of {c} standard errors, {n} futures: x{total:.3f} {span}')

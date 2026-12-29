"""grade.py FILES     The registered reading of README.md. Lines of `goal`: opening, rows left, play, then the locks to the end when the player aims at nothing, at the target, four too few and four too many."""
import sys, numpy as np
LEFT, TARGET, TIMES = 12, 165, 10000; NAMES = ('none', 'right', 'four too few', 'four too many')
X = np.array([[int(v) for v in l.split(',')] for f in sys.argv[1:] for l in open(f) if l.count(',') == 6]); ROWS = sorted(set(X[:, 1]))
# How often a game stands at so many rows twelve locks before the target, from the walk of research/headroom/leave (branch research/opus/headroom).
w = {r: np.exp(-((TARGET - LEFT - 8.126 + 1.8588 * r - 183.1) ** 2) / 2 / (.2073 * (100 - r))) for r in ROWS}
ids = sorted(set(X[:, 0])); at = {o: i for i, o in enumerate(ids)}; N = np.zeros((len(ids), len(ROWS))); H = np.zeros((len(ids), len(ROWS), 4)); L = H.copy()
for o, r, _, *n in X: i, j = at[o], ROWS.index(r); N[i, j] += 1; H[i, j] += np.array(n) <= LEFT; L[i, j] += n
rng = np.random.default_rng(1); D = rng.multinomial(len(ids), np.ones(len(ids)) / len(ids), TIMES); W = np.array([w[r] for r in ROWS]); W /= W.sum()
print(f'{len(ids)} openings, {len(X)} futures, each played with four aims; the last {LEFT} locks before {TARGET}')
for j, r in enumerate(ROWS): p = H[:, j].sum(0) / N[:, j].sum(); m = L[:, j].sum(0) / N[:, j].sum(); print(f'  {r} rows left: weight {W[j]:.3f}, {int(N[:, j].sum())} futures; in time ' + ', '.join(f'{n} {v:.2%}' for n, v in zip(NAMES, p)) + '; locks on average ' + ', '.join(f'{v:.3f}' for v in m))
total = lambda h, n: ((h / n[..., None]) * W[:, None]).sum(-2); p = total(H.sum(0), N.sum(0)); P = total(np.einsum('to,ojk->tjk', D, H), D @ N)
for name, a, b in (('MAIN: right against four too few', 1, 2), ('right against none', 1, 0), ('four too few against none', 2, 0), ('right against four too many', 1, 3)):
    x = P[:, a] / P[:, b]; lo, hi = np.percentile(x, [2.5, 97.5]); print(f'{name}: chance x{p[a] / p[b]:.3f} [{lo:.3f}, {hi:.3f}]' + ('   ' + ('pass' if lo > 1 else 'no') if name[0] == 'M' else ''))

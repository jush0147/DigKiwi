"""regions2.py BATCH_RESULTS   After the fact: what kind of board does the net undervalue? Split halves by seed, both ways."""
import sys, io, contextlib; sys.path.insert(0, 'research/atlas')
with contextlib.redirect_stdout(io.StringIO()):
    from regions import *
X = F[:, :8]; e = err; cl = np.searchsorted(seeds, seed)
def ci(m, v=e): return mean_ci(lambda a, b, c, d: a / np.maximum(b, 1) - c / np.maximum(d, 1), *by_seed(m, v), *by_seed(np.ones(len(e), bool), v), n=2000)
s, i = np.polyfit(said, cost, 1); B = []
for _ in range(1000):
    k = np.concatenate([IDX for IDX in ()]) if False else np.isin(cl, rng.integers(0, len(seeds), len(seeds))); B.append(np.polyfit(said[k], cost[k], 1)[0])
print('cost paid per row said: %.3f, spread over seeds %.3f' % (s, np.std(B)))
print('by what was said (tenths):', ' '.join('%.2f:%+.2f' % (said[q].mean(), e[q].mean() - e.mean()) for q in np.array_split(np.argsort(said), 10)))
def held(G, name):
    out = np.empty(len(e)); G = np.hstack([G, np.ones((len(G), 1))])
    for a in (0, 1):
        tr = seed % 2 == a; mu, sd = G[tr].mean(0), G[tr].std(0) + 1e-9; mu[-1], sd[-1] = 0, 1; Q = (G - mu) / sd
        w = np.linalg.solve(Q[tr].T @ Q[tr] + 30 * np.eye(Q.shape[1]), Q[tr].T @ e[tr]); out[~tr] = (Q @ w)[~tr]
    low = np.zeros(len(e), bool); high = low.copy()
    for a in (0, 1): t = seed % 2 != a; low |= t & (out <= np.quantile(out[t], .1)); high |= t & (out >= np.quantile(out[t], .9))
    print('%-34s lowest tenth %s   highest tenth %s   explained %.4f' % (name, ci(low), ci(high), 1 - ((e - out) ** 2).sum() / ((e - e.mean()) ** 2).sum())); return low
hand = F[:, 8:15]
all_ = held(np.hstack([F, X ** 2, said[:, None]]), 'registered, both halves'); held(said[:, None], 'only what was said'); held(np.hstack([X, X ** 2]), 'only the shape'); held(hand, 'only Hold'); held(np.hstack([X, X ** 2, hand]), 'shape and Hold')
for n, x in zip(names, X.T): print('  %-15s in the lowest tenth %.2f, everywhere %.2f' % (n, x[all_].mean(), x.mean()))
print('  Hold in the lowest tenth:', ' '.join('%s %.0f%% (%.0f%%)' % (p, 100 * hand[all_, i].mean(), 100 * hand[:, i].mean()) for i, p in enumerate('IOTSZJL')), ' said %.2f, everywhere %.2f' % (said[all_].mean(), said.mean()))
for i, p in enumerate('IOTSZJL'): print('  Hold %s: %s' % (p, ci(hand[:, i] == 1)))
for v in range(5): m = X[:, 2] == v; print('  covered %d: %d boards %s' % (v, m.sum(), ci(m) if m.sum() > 100 else ''))
for a, b in ((0, 6), (6, 10), (10, 14), (14, 18), (18, 40)): m = (X[:, 0] >= a) & (X[:, 0] < b); print('  cells %d to %d: %d boards %s' % (a, b - 1, m.sum(), ci(m)))

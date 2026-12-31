"""exam.py FILES..     Reads the lines of the example reveal: pairs of the best lock that clears nothing (it fills the garbage up to nine rows at once) and the best one that clears a row, close to each
other by V2 Wide's word, both played on in the same futures without peeking. Cost differences in rows, above zero = clearing nothing first is cheaper. Rules in percent of the pace over all locks walked;
95% by whole seeds. T = 0 is the mean with the luck of the reveals taken off; T = 1.35 (a goal of 165 locks) is -log(mean(exp(-T c)))/T with it left in."""
import json, sys, numpy as np
T, walked, X = 1.35, {}, []
price = lambda c: c.mean() - np.log(np.mean(np.exp(-T * (c - c.mean())))) / T
for f in sys.argv[1:]:
    for l in open(f):
        v = l.rstrip('\n').split('\t')
        if v[0] == '#': assert v[1] not in walked; walked[v[1]] = int(v[2]); continue
        c = [np.array(x.split(','), float) / 1000 for x in v[9:13]]
        X.append((v[0], int(v[2]), float(v[3]), int(v[4]), int(v[5]), int(v[6]), (c[2] - c[0]).mean(), price(c[3]) - price(c[1])))
seeds = sorted(walked); S = np.array([seeds.index(x[0]) for x in X]); g, gap, dig, same, first, d, tilt = np.array([x[1:] for x in X]).T; n = len(seeds); N = np.array([walked[s] for s in seeds])
W = np.random.default_rng(3).multinomial(n, np.ones(n) / n, 20000); put = np.where(gap == 0, first == 1, gap < 0)
def mean(m, y):
    if m.sum() < 5: return f'n={m.sum()}'
    a, b = np.bincount(S[m], y[m], n), np.bincount(S[m], minlength=n); q = (W @ a) / np.maximum(W @ b, 1); return 'n=%d %+.3f [%+.3f, %+.3f]' % (m.sum(), y[m].mean(), *np.percentile(q, [2.5, 97.5]))
def rule(m, y, half=None):
    a, w, k = np.bincount(S[m], y[m], n), W, N
    if half is not None: h = np.arange(n) % 2 == half; a, k = a * h, N * h
    return '%+.3f%% [%+.3f, %+.3f]' % (a.sum() / k.sum() / .00535, *np.percentile((w @ a) / np.maximum(w @ k, 1) / .00535, [2.5, 97.5]))
BONUS = {3: .07, 4: .07, 5: .07, 6: .04, 7: .01}
print(f'{n} seeds, {N.sum()} locks walked, {len(X)} pairs ({(g < 9).sum()} with fewer than nine rows in view)')
b = np.array([BONUS.get(int(x), 0) for x in g]); flip = ~put & (gap <= b) & (g < 8)
print(f'REGISTERED RULE changes {flip.sum()} locks, {100 * flip.sum() / N.sum():.2f}%: T 0 {rule(flip, d)}, T 1.35 {rule(flip, tilt)}; a changed lock saves {mean(flip, d)} rows, T 1.35 {mean(flip, tilt)}')
print('   halves of the seeds, T 0:', rule(flip & (S % 2 == 0), d, 0), rule(flip & (S % 2 == 1), d, 1))
print('Cost of clearing first less cost of filling up first, by rows in view:')
for name, m in (('the same word to 0.0005', abs(gap) <= .0005), ('and only the order differs', (abs(gap) <= .0005) & (same == 1)), ('word gap -0.1 to 0', (gap >= -.1) & (gap < -.0005)), ('0 to 0.05', (gap > .0005) & (gap <= .05)), ('0.05 to 0.1', (gap > .05) & (gap <= .1)), ('0.1 to 0.2', gap > .1)):
    for t, y in (('T 0', d), ('T 1.35', tilt)): print(f'  {name}, {t}: ' + '; '.join(f'{k} rows: ' + mean(m & np.isin(g, r), y) for k, r in (('3-5', (3, 4, 5)), ('6', (6,)), ('7', (7,)), ('8', (8,)), ('9', (9,)))))
print('Bonus for filling up, chosen on one half of the seeds and priced on the other:')
grid = [0, .01, .02, .03, .04, .06, .08, .1, .13, .16, .2]; get = np.zeros(len(X), bool)
for h in (0, 1):
    pick = {}
    for k in range(3, 9): pick[k] = max(grid, key=lambda z: d[(S % 2 == h) & (g == k) & ~put & (gap <= z) & (z > 0)].sum())
    print('   half', h, 'chooses', pick); get |= (S % 2 != h) & ~put & (gap <= np.array([pick.get(int(k), 0) for k in g])) & np.array([pick.get(int(k), 0) > 0 for k in g])
print(f'   changes {get.sum()} locks: T 0 {rule(get, d)}, T 1.35 {rule(get, tilt)}')

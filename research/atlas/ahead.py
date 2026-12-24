"""ahead.py BATCH_RESULTS   What seeing further is worth: the same player on the same 128 seeds, knowing K pieces besides Hold and D rows."""
import csv, glob, sys
import numpy as np
F = {r['seed']: r for r in csv.DictReader(open('research/atlas/results/fewest.csv'))}; S = list(F)
def games(n):
    d = {}
    for f in glob.glob('%s/glimpse-%s-?/games.csv' % (sys.argv[1], n)):
        for l in open(f): v = l.split(','); d[v[0]] = int(v[1])
    assert set(d) == set(S), (n, len(d)); return np.array([d[s] for s in S], float)
ARMS = [('k6', 6, 0), ('k6d9', 6, 9), ('k8', 8, 11), ('k10', 10, 13), ('k14', 14, 17), ('k20', 20, 23), ('k30', 30, 33), ('k45', 45, 48), ('k70', 70, 73)]
if __name__ == '__main__':
    G = {n: games(n) for n, _, _ in ARMS}; W = {n: games(n) for n in ('k20w', 'k70w')}
    legal, best = (np.array([float(F[s][k]) for s in S]) for k in ('legal_neon115', 'beam_240000'))
    rng = np.random.default_rng(4); I = rng.integers(0, len(S), (4000, len(S)))
    ci = lambda x: '[%+.2f, %+.2f]' % tuple(np.percentile(x[I].mean(1), (2.5, 97.5)))
    print('legal in #115 %.2f, fewest found with everything known %.2f' % (legal.mean(), best.mean()))
    old = None
    for n, k, d in ARMS:
        y = G[n]; x = y - G['k6']; step = '' if old is None else '  against the row above %+.2f %s' % ((y - old).mean(), ci(y - old)); old = y
        print('K %2d D %2d  mean %.2f sd %.2f best %d  <=170 %d  <=165 %d  died %d  against legal knowledge %+.2f %s%s' % (k, d, y.mean(), y.std(ddof=1), y.min(), (y <= 170).sum(), (y <= 165).sum(), (y == 999).sum(), x.mean(), ci(x), step))
    for n in W: x = W[n] - G[n[:-1]]; print('%s: width 1,024 mean %.2f, against 256 %+.2f %s' % (n[:-1], W[n].mean(), x.mean(), ci(x)))
    # Where half of the way from K 6 to K 70 is won, by a straight line between arms.
    A = np.stack([G[n] for n, _, _ in ARMS if n != 'k6d9']); K = np.array([k for n, k, _ in ARMS if n != 'k6d9'])
    def half(m):
        w = (m[0] - m) / (m[0] - m[-1]); i = int(np.argmax(w >= .5)); return K[i - 1] + (K[i] - K[i - 1]) * (.5 - w[i - 1]) / (w[i] - w[i - 1])
    B = [half(A[:, i].mean(1)) for i in I]; m = A.mean(1)
    print('half of the way at K %.1f [%.1f, %.1f]' % (half(m), *np.percentile(B, (2.5, 97.5)))); print('share of the way:', ' '.join('%d:%.0f%%' % (k, 100 * v) for k, v in zip(K, (m[0] - m) / (m[0] - m[-1]))))
    print('correlation with the legal games:', ' '.join('%d:%.2f' % (k, np.corrcoef(a, A[0])[0, 1]) for k, a in zip(K, A)), ' with the fewest found:', ' '.join('%d:%.2f' % (k, np.corrcoef(a, best)[0, 1]) for k, a in zip(K, A)))

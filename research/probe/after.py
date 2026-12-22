"""After the frozen verdict: how the shortfall looks and what it does to the record estimate. Usage: python3 after.py DIR RULES.json GAMES_DIR"""
import glob, json, sys
import numpy as np
rng = np.random.default_rng(1)
seeds = [l.strip() for l in open('seeds.txt')]
A = {k: {r[0]: np.array(r[1:], float) for f in glob.glob(f'{sys.argv[1]}/{k}-*.csv') for r in [l.strip().split(',') for l in open(f)]} for k in ('0', '16', '64')}
M = {k: np.array([A[k][s] for s in seeds]) for k in A}
pick = rng.integers(256, size=(10000, 256))
ci = lambda f: np.percentile([f(i) for i in pick], [2.5, 97.5]).round(3).tolist()
rate = M['0'][:, 0].mean() / 100
for k in ('16', '64'):
    d = M[k][:, 0] - M['0'][:, 0]; c, h = M[k][:, 3], M[k][:, 4]
    print(f'{k}: changed {c.mean():.1f} locks a game, hoped {h.mean():.2f} rows = {h.mean() * rate:.2f} pieces, got {-d.mean():.2f} pieces = {-d.mean() / (h.mean() * rate):.0%}, per change {-d.mean() / c.mean():.3f} pieces')
    print('   sd ratio', round(M[k][:, 0].std() / M['0'][:, 0].std(), 3), ci(lambda i: M[k][i, 0].std() / M['0'][i, 0].std()))
    print('   correlation of gain with hoped rows', round(np.corrcoef(h, -d)[0, 1], 3), 'with changes', round(np.corrcoef(c, -d)[0, 1], 3))
    print('   better, same, worse:', (d < 0).sum(), (d == 0).sum(), (d > 0).sum())
d = M['64'][:, 0] - M['16'][:, 0]
print('64 minus 16:', round(d.mean(), 2), ci(lambda i: d[i].mean()))
r = json.load(open(sys.argv[2]))['score/161/main']
S = []
for f in glob.glob(sys.argv[3] + '/test-*'):
    for l in open(f):
        g = json.loads(l)
        S.append(next((7 * k for k, x in enumerate(g['trail'], 1) if x[1] < r[str(7 * k)] - 1e-9), min(g['locks'], 161)))
S = np.array(S); t = lambda k, slow: np.mean([max(10, 3 + min(s, k) / 4 + max(0, s - k) * slow) for s in S])
for gain in (0.31, 1.04, 1.77):
    print(f'if the mean falls by {gain}:', {slow: {k: round(2.11 ** (gain * max(0, 148 - k) / 148) * t(161, slow) / t(k, slow), 2) for k in (0, 28, 42, 56, 70, 98)} for slow in (1., 2.)})

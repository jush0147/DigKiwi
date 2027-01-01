"""forms.py BOARDS ROOM.. -- NAME=STEPS:LAST:TIME..    STEPS: `trial_steps`, the first LAST futures; TIME: that of one trial. What each way to play trials out would know of the true differences between locks (the strong follower of #417, 48 futures of
its own) beyond the word of V2 Wide: with endless futures (R2), with 16 futures a lock, and with as many as the first plays in the time of 16 and 8. Half of the luck off. All against the first; 95% by whole walks (SURE=99.3: another level)."""
import sys, os, numpy as np; from load import *
k = sys.argv.index('--'); W = boards(sys.argv[1]); D = {}
for f in sys.argv[2:k]:
    for l in open(f): s, t, _, *x = l.rstrip('\n').split('\t'); D[s, t] = {int(a.split(':')[1]): np.array(v.split(','), float) for a, v in (y.split('=') for y in x) if a[0] == 't'}
def cost(z): z = np.array(z.split(','), float); n = len(z) // 4; a = z[:-1].reshape(n, 4); return PACE * n - a[:, 0].sum() + (z[-1] + a[:, 1:3].sum() / 2) / 1000
ways, ms = {}, {}
for a in sys.argv[k + 1:]:
    n, f = a.split('='); f, last, t = f.rsplit(':', 2); ways[n] = {}; ms[n] = float(t)
    for l in open(f): s, t, *x = l.rstrip('\n').split('\t'); ways[n][s, t] = {int(y.split('=')[0]): np.array([cost(z) for z in y.split('=')[1].split(';')[:int(last)]]) for y in x}
LOW = (100 - float(os.environ.get('SURE', 95))) / 2; rows = {n: [] for n in ways}; at = []
for b in W:
    if b not in D or not all(b in w for w in ways.values()): continue
    w = W[b][0]
    for j in range(1, len(w)):
        if j not in D[b] or not all(j in x[b] for x in ways.values()) or w[j] - w[0] > 1: continue
        s = D[b][j] - D[b][0]; g = [x[b][j] - x[b][0] for x in ways.values()]
        if max(abs(s.mean()), *(abs(x).max() for x in g)) > 20: continue
        at.append(b[0])
        for n, x in zip(ways, g): m = len(x) // 8; rows[n].append((w[j] - w[0], s.mean(), s.var(ddof=1) / len(s), x.mean(), x[:m * 8].reshape(m, 8).mean(1).var(ddof=1) * 8, len(x)))
at = np.unique(at, return_inverse=True)[1]; N = at.max() + 1; R = np.random.default_rng(1).multinomial(N, np.ones(N) / N, 4000)
def stat(A, c, slow):
    w, s, sn, x, one, n = A.T; bins = [(w >= lo) & (w < hi) for lo, hi in ((0, .1), (.1, .4), (.4, 1.01))]; out = np.zeros(6)
    for m in bins:
        B = np.c_[np.ones(m.sum()), w[m]]; q = c[m]; h = np.linalg.solve(B.T @ (q[:, None] * B), B.T @ (q[:, None] * np.c_[s, x][m])); rs, rx = (np.c_[s, x][m] - B @ h).T
        vs, vx, cv, e = (q * (rs ** 2 - sn[m])).sum() / q.sum(), (q * (rx ** 2 - one[m] / n[m])).sum() / q.sum(), (q * rs * rx).sum() / q.sum(), (q * one[m]).sum() / q.sum()
        out += q.sum() * np.array([vs, e, *(cv * cv / (vx + e / i) for i in (1e9, 16, 16 / slow, 8 / slow))])
    return np.r_[out[1] / c.sum(), out[2:] / out[0]]
base = None
for n, A in rows.items():
    A = np.array(A); slow = ms[n] / ms[next(iter(ms))]; x = stat(A, np.ones(len(A)), slow); r = np.array([stat(A, z[at].astype(float), slow) for z in R]); base = base or (x, r); q = np.percentile(r, [LOW, 100 - LOW], 0); d = np.percentile(r - base[1], [LOW, 100 - LOW], 0)
    print(f'{n:11} time {slow:.2f}  noise of one {x[0]:.3f} | endless {x[1]:.3f} [{q[0][1]:.2f}, {q[1][1]:.2f}]' + ''.join(f' | {t} {x[i]:.3f}' + (f' less base {x[i] - base[0][i]:+.3f} [{d[0][i]:+.3f}, {d[1][i]:+.3f}]' if slow != 1 or n != next(iter(ms)) else '') for i, t in ((2, '16 futures'), (3, 'time of 16'), (4, 'time of 8'))))

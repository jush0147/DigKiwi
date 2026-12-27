"""slow_grade.py FILE..   The slow player against V2 Wide 48 Net in endless garbage, from lines of `slow_race`. Rows a lock with the luck of the reveals taken off; the multiple of the luck
comes from both players together. The first twenty locks of the slow player, on boards that V2 Wide left, do not count. Intervals over whole walks."""
import sys, numpy as np
A = {}
for f in sys.argv[1:]:
    for l in open(f):
        p, s, *x = l.rstrip('\n').split('\t')
        if len(x) == 6: A.setdefault((p == 'plain', s, f), []).append([float(v) for v in x])
Z = [(k[0], np.array(v)[0 if k[0] else 2:]) for k, v in A.items()]; Z = [z for z in Z if len(z[1])]
d = {q: np.concatenate([z[:, 0] - z[:, 0].mean() for p, z in Z if p == q]) for q in (True, False)}; l = {q: np.concatenate([z[:, 1] - z[:, 1].mean() for p, z in Z if p == q]) for q in (True, False)}
c = sum((d[q] * l[q]).sum() for q in d) / sum((l[q] ** 2).sum() for q in l); r = np.random.default_rng(1); out = {}
for q, name in ((True, 'V2 Wide 48 Net'), (False, 'slow player')):
    W = [z for p, z in Z if p == q]; n = np.array([10 * len(z) for z in W]); raw = np.array([z[:, 0].sum() for z in W]); y = np.array([(z[:, 0] - c * z[:, 1]).sum() for z in W]); R = r.multinomial(len(W), np.ones(len(W)) / len(W), 20000)
    out[q] = y.sum() / n.sum(), (R @ y) / (R @ n), raw.sum() / n.sum(), (R @ raw) / (R @ n); print(f'{name}: {len(W)} walks, {n.sum()} locks, {out[q][0]:.4f} rows a lock without luck, {out[q][2]:.4f} as dug, other lock on {100 * sum(z[:, 2].sum() for z in W) / n.sum():.1f}%, games lost {int(sum(z[:, 3].sum() for z in W))}, {sum(z[:, 5].sum() for z in W) / n.sum():.2f} s a lock')
print(f'multiple of the luck taken off: {c:.3f}')
for i, name in ((0, 'MAIN: slow player, luck taken off'), (2, 'as dug')): g = 100 * (out[False][i] / out[True][i] - 1); v = np.percentile(100 * (out[False][i + 1] / out[True][i + 1] - 1), [2.5, 97.5]); print(f'{name}: {g:+.2f}% [{v[0]:+.2f}, {v[1]:+.2f}] rows a lock, about {-1.832 * g:+.2f} pieces a hundred rows [{-1.832 * v[1]:+.2f}, {-1.832 * v[0]:+.2f}]')

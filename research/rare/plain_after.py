"""Not registered: the comparison of PLAIN.md at stricter thresholds, and without the largest narrow group. Usage: plain_after.py PLAIN RESULTS"""
import glob, sys, numpy as np
np.seterr(divide='ignore'); rng = np.random.default_rng(0)
load = lambda p, t: (lambda x: lambda n: x[:, 5 + n - t + 20])(np.array([[float(a) for a in open(f).read().split(',')] for f in sorted(glob.glob(p))]))
P, Q = load(f'{sys.argv[1]}/C/*.txt', 163), load(f'{sys.argv[2]}/tilt-*/?????-0.txt', 161)
mix = lambda p, q: np.exp(.14 * np.log(p) + .86 * np.log(q))
def row(name, a, b, c):
    i = rng.integers(len(a), size=(10000, len(a))); A, B = a[i].mean(1), b[i].mean(1)
    C = c[rng.integers(len(c), size=(10000, len(c)))].mean(1)
    f = lambda m, v: '%.2f [%.2f, %.2f]' % (m, *np.percentile(v, [2.5, 97.5]))
    print(f'{name}: plain {a.mean():.3g}, narrow {c.mean():.3g}, largest share {a.max() / a.sum():.0%} and {c.max() / c.sum():.0%}, R {f(c.mean() / a.mean(), C / A)}, R/S {f(c.mean() / mix(a.mean(), b.mean()), C / mix(A, B))}')
for t in (161, 160, 159): row(f'<= {t}', P(t), P(t + 1), Q(t))
c = Q(161); row('<= 161 without the largest narrow group', P(161), P(162), np.delete(c, c.argmax()))

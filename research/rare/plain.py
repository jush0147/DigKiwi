"""Reads the runs of PLAIN.md. Usage: plain.py research/rare/plain [RESULTS of the batch branch, holding tilt-*/SEED-0.txt]"""
import glob, os, sys, numpy as np
D, rng = sys.argv[1], np.random.default_rng(0)
def load(files, target):
    x = {}
    for f in files:
        v = open(f).read().strip().split(','); assert len(v) == 26 and v[0] == os.path.basename(f)[:5], f
        x[int(v[0])] = [float(a) for a in v[1:]]
    x = np.array([x[s] for s in sorted(x)]); return x, lambda t: x[:, 4 + t - target + 20]
def cpu(step): return sum(sum(map(float, open(f).read().split(',')[:2])) for f in glob.glob(f'{D}/{step}/*.cpu')) / 3600
def show(name, q):
    m, e = q.mean(), q.std(ddof=1) / len(q) ** .5
    print(f'  {name} {m:.3g} ± {e:.2g} (relative {e / m if m else float("nan"):.0%}, largest share of one group {q.max() / max(q.sum(), 1e-300):.0%})'); return m, e
leaf = {l.split(',')[0]: int(l.split(',')[1]) for f in glob.glob('research/leaf/results/plain-*.csv') for l in open(f)}
for f in sorted(glob.glob(f'{D}/A/*.txt')):
    s, n = open(f).readline().split(',')[:2]; print('A', s, 'replayed', n, 'of #109', leaf[s], 'same' if int(n) == leaf[s] else 'DIFFERENT -> STOP')
used = cpu('A')
fb = glob.glob(f'{D}/B/*.txt')
if len(fb) > 1:
    x, P = load(fb, 175); used += cpu('B')
    print(f'B: {len(x)} groups of 24, {cpu("B"):.2f} CPU hours, effective openings {x[:, 0].mean():.1f}, top outs {x[:, 2].sum():.0f}')
    for t, k in ((175, 97), (170, 5), (165, 0)): m, e = show(f'P(N <= {t}), #109 counts {k}/3000 = {k / 3000:.3g}:', P(t)); z = k and (m - k / 3000) / (e * e + k / 3000 * (1 - k / 3000) / 3000) ** .5; print(f'    differs by {z:+.2f} combined standard errors' if k else '    never seen in #109')
    rate = cpu('B') / len(x) / 24 / 175 * 64 * 163
    print(f'forecast from B: {rate:.3f} CPU hours for a group of C, {used + 16 * rate:.1f} in all with 16 groups, {used + 40 * rate:.1f} with 40')
fc = glob.glob(f'{D}/C/*.txt')
if len(fc) > 1:
    x, P = load(fc, 163); used += cpu('C')
    print(f'C: {len(x)} groups of 64, {cpu("C"):.2f} CPU hours, effective openings {x[:, 0].mean():.1f} each and {x[:, 0].sum():.0f} in all, top outs {x[:, 2].sum():.0f}')
    for t in (157, 159, 160, 161, 162, 163): show(f'P(N <= {t})', P(t))
    print(f'forecast from C: {used + max(40 - len(x), 0) * cpu("C") / len(x):.1f} CPU hours in all with 40 groups')
    a, b = P(161), P(162); i = rng.integers(len(a), size=(10000, len(a))); A, B = a[i].mean(1), b[i].mean(1)
    mix = lambda p, q: np.exp(.14 * np.log(p) + .86 * np.log(q))
    ci = lambda v: '%.2f [%.2f, %.2f]' % (v[0], *np.percentile(v[1], [2.5, 97.5]))
    print('S =', ci((mix(a.mean(), b.mean()) / a.mean(), mix(A, B) / A)))
    if len(sys.argv) > 2:
        fn = glob.glob(f'{sys.argv[2]}/tilt-*/?????-0.txt'); print(f'narrow: {len(fn)} of 40 groups')
        if len(fn) == 40:
            y, Q = load(fn, 161); c = Q(161); C = c[rng.integers(len(c), size=(10000, len(c)))].mean(1)
            print(f'  effective openings {y[:, 0].mean():.1f} each'); show('P(N <= 161)', c)
            print('R =', ci((c.mean() / a.mean(), C / A))); print('R / S =', ci((c.mean() / mix(a.mean(), b.mean()), C / mix(A, B))))
fd = glob.glob(f'{D}/D/*.txt')
if len(fd) > 1:
    z, V = load(fd, 167); used += cpu('D')
    print(f'D: {len(z)} groups of 48, {cpu("D"):.2f} CPU hours, effective openings {z[:, 0].mean():.1f} each')
    d = {t: show(f'P(N <= {t})', V(t)) for t in (161, 162, 163, 164, 165, 166, 167)}
    for t in (161, 163): m, e = show(f'  C at {t}:', load(fc, 163)[1](t)); print(f'    D differs from C by {(d[t][0] - m) / (d[t][1] ** 2 + e * e) ** .5:+.2f} combined standard errors')
    print(f'  P(N <= 165) plus 3 standard errors {d[165][0] + 3 * d[165][1]:.3g}, B gave {load(fb, 175)[1](165).mean():.3g}')
print(f'{used:.2f} CPU hours so far')

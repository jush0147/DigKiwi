"""How much of a lock's lucky price, beyond its mean, is still being made after four locks? Existing data of step nine: 48 futures of 4 locks by the cheap follower (luck kept) and 48 other futures of 8 locks by V2 Wide.
x = price - mean of a lock minus the same of the first lock. Independent halves give the signal without the noise."""
# Run it in research/batch/results of the batch branch, where the data of step nine lie.
import sys, gzip, glob, numpy as np
T = float(sys.argv[1]); H = 'lucky-first-*/lucky.tsv.gz'
def price(x): m = x.mean(); return -np.log(np.mean(np.exp(-T * (x - m)))) / T
rows = []; seeds = []
for f in sorted(glob.glob(H)):
    for l in gzip.open(f, 'rt'):
        v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[4:]]
        if len(L) < 2 or any(len(x) != 5 for x in L): continue
        a = [[np.array([float(y) for y in x[1 + q].split(',')]) / 1000 if x[1 + q] else np.zeros(0) for q in range(4)] for x in L]
        for j in range(1, len(L)):
            # columns: 4 locks luck off, 4 locks luck kept, 8 locks luck off, 8 locks luck kept
            if any(len(a[j][q]) != len(a[0][q]) or len(a[0][q]) < 48 for q in range(4)): continue
            r = [float(L[j][0])]
            for q in (1, 3):
                for h in (0, 1):
                    r += [price(a[j][q][h::2]) - price(a[0][q][h::2])]
            for q in (0, 2):
                for h in (0, 1): r += [(a[j][q][h::2]).mean() - (a[0][q][h::2]).mean()]
            for q in (1, 3): r += [a[0][q].std()]
            rows.append(r); seeds.append(v[0])
R = np.array(rows); names = sorted(set(seeds)); at = np.array([names.index(s) for s in seeds]); n = len(names)
print(len(R), 'pairs of', n, 'seeds; spread of one future, 4 locks', R[:, 9].mean().round(3), '8 locks', R[:, 10].mean().round(3))
def stat(w):
    c = lambda a, b: np.sum(w * a * b) / w.sum() - np.sum(w * a) * np.sum(w * b) / w.sum() ** 2
    out = {}
    for name, i in (('shape', 1), ('mean', 5)):
        x1, x2, y1, y2 = R[:, i], R[:, i + 1], R[:, i + 2], R[:, i + 3]
        s4, s8, s48 = c(x1, x2), c(y1, y2), c((x1 + x2) / 2, (y1 + y2) / 2)
        out[name] = (s4, s8, s48, s48 / s4, s48 / np.sqrt(max(s4 * s8, 1e-12)), np.sqrt(max(s8 - s48 ** 2 / s4, 0)))
    return out
r = np.random.default_rng(1); full = stat(np.ones(len(R))); B = [stat(np.bincount(r.integers(0, n, n), minlength=n)[at].astype(float)) for _ in range(1000)]
for k in full:
    q = np.array([b[k] for b in B]); lo, hi = np.percentile(q, [2.5, 97.5], axis=0)
    print(k, '; '.join(f'{t} {full[k][i]:.4f} [{lo[i]:.4f}, {hi[i]:.4f}]' for i, t in enumerate(('signal 4', 'signal 8', 'shared', 'slope 8 on 4', 'correlation', 'spread of the new part'))))

#!/usr/bin/env python3
"""Between the candidates of ONE lock, how much does the lucky part of a board's worth differ, next to its mean? (for #360)

    python3 lucky_part.py plain digkiwi-batch/research/batch/results/tastes-*/tastes.tsv.gz

Every candidate was played on by V2 Wide in the same 48 futures. The futures are split into halves, so the noise drops out of the
products. Lucky worth = log(mean(exp(-T cost))) / T; lucky part = lucky worth - mean worth. Whole walks are drawn again for the bounds.
Candidates that were far behind after 12 futures were not played further (as the study was set up) and are left out here."""
import gzip, sys
import numpy as np

rng = np.random.default_rng(1)
rows, alone = [], 0
for f in sys.argv[2:]:
    for l in gzip.open(f, 'rt'):
        v = l.rstrip('\n').split('\t')
        if sys.argv[1] in ('all', v[0]):
            t = [x.split(';') for x in v[12:]]
            t = [(float(h.split(',')[3]), [float(x) / 1000 for x in c.split(',')]) for h, c in t if c.count(',') == 47]
            alone += len(t) < 2
            if len(t) > 1:
                rows.append((f + v[2], np.array([c for _, c in t]), -np.array([w for w, _ in t])))
names = {w: i for i, w in enumerate(sorted({r[0] for r in rows}))}
walk = np.array([names[r[0]] for r in rows])
choice = len(rows) / (len(rows) + alone)
print(f'{len(rows)} boards on {len(names)} walks, {np.mean([len(r[1]) for r in rows]):.1f} candidates each; {alone} more boards had one candidate in the running, so a lock has a choice {choice:.0%} of the time')
print('Rows a lock below: over ALL locks, those without a choice counted as nothing.')

mean = lambda c: -c.mean(1)
lucky = lambda c, t: np.log(np.exp(-t * c).mean(1)) / t
dot = lambda x, y: ((x - x.mean()) * (y - y.mean())).sum()
again = lambda: rng.integers(0, len(names), (4000, len(names)))

def per_lock(y):
    y = np.asarray(y) * choice
    s, n, j = np.bincount(walk, y), np.bincount(walk), again()
    return '%+.4f [%+.4f, %+.4f]' % (np.mean(y), *np.percentile(s[j].sum(1) / n[j].sum(1), [2.5, 97.5]))

for t in (1.35, 1.67):
    print(f'\nT = {t}')
    x, pick, weights = [], [], (.1, .2, .3, .5, 1.)
    for _, c, word in rows:
        r, g = np.zeros(7), np.zeros(len(weights))
        for _ in range(8):
            p = rng.permutation(48)
            for h in (p, np.r_[p[24:], p[:24]]):
                a, b = c[:, h[:24]], c[:, h[24:]]
                ma, mb, la, lb = mean(a), mean(b), lucky(a, t), lucky(b, t)
                r += [dot(ma, mb), dot(la, lb), dot(la - ma, lb - mb), (dot(ma, lb) + dot(la, mb)) / 2, dot(word - ma, word - mb),
                      (dot(ma, lb - mb) + dot(mb, la - ma)) / 2, 0]
                g += [lb[(ma + k * (la - ma)).argmax()] - lb[ma.argmax()] for k in weights]
        r /= 16
        r[6] = len(c) - 1
        x.append(r)
        pick.append(g / 16)
    x, pick = np.array(x), np.array(pick)
    f = lambda s: np.array([(s[0] / s[6]) ** .5, (s[2] / s[6]) ** .5, s[3] / (s[0] * s[1]) ** .5, s[5] / (s[0] * s[2]) ** .5, (s[4] / s[6]) ** .5])
    g = np.array([np.bincount(walk, x[:, i]) for i in range(7)]).T
    e, lo, hi = f(x.sum(0)), *np.percentile([f(g[j].sum(0)) for j in again()], [2.5, 97.5], axis=0)
    for i, n in enumerate(['mean worth, spread (rows)', 'lucky part, spread (rows)', 'mean worth and lucky worth, correlation',
                           'mean worth and lucky part, correlation', "error of the search's own word on the mean, spread (rows)"]):
        print(f'  {n}: {e[i]:.4f} [{lo[i]:.4f}, {hi[i]:.4f}]')
    # If both were known without error: the seen means drawn in by their noise, the lucky part drawn as a normal at the measured spread.
    top, all_var = [], (x[:, 0].sum() / x[:, 6].sum())
    for _, c, _ in rows:
        noise = np.var(c - c.mean(0), axis=1, ddof=1).mean() / 48
        k = all_var / (all_var + noise)
        m = (mean(c) - mean(c).mean()) * k + rng.normal(0, (noise * k) ** .5, (2000, len(c)))
        v = m + rng.normal(0, e[1], m.shape)
        top.append((v.max(1) - v[np.arange(2000), m.argmax(1)]).mean())
    print(f'  choosing by the lucky worth instead of the mean, both known exactly (model): {per_lock(np.array(top))} rows a lock, x{np.exp(60 * t * choice * np.mean(top)):.2f} over 60 locks if single locks add up')
    for i, k in enumerate(weights):
        print(f'  the same known from 24 futures, lucky part times {k}: {per_lock(pick[:, i])} rows a lock')

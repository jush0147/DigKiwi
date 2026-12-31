"""games.py FILE..     Pairs of whole games `seed usual even` (locks for 100 holes): mean difference, 95% by pairs, and the short games."""
import gzip, sys, numpy as np
A = np.array([l.split()[1:3] for f in sys.argv[1:] for l in gzip.open(f, 'rt')], float); d = A[:, 1] - A[:, 0]; n = len(d); se = d.std(ddof=1) / n ** .5; R = np.random.default_rng(1)
print(f'{n} pairs; usual {A[:, 0].mean():.3f}, evenly spread {A[:, 1].mean():.3f}; difference {d.mean():+.3f} [{d.mean() - 1.96 * se:+.3f}, {d.mean() + 1.96 * se:+.3f}], se {se:.4f}; spread of a game {A[:, 0].std(ddof=1):.2f} and {A[:, 1].std(ddof=1):.2f}')
for t in (166, 170, 172, 175, 178):
    c = (A <= t).astype(int); b = [np.subtract(*c[R.integers(0, n, n)].sum(0)[::-1]) for _ in range(4000)]; print(f'games of {t} locks or fewer: {c[:, 0].sum()} and {c[:, 1].sum()}, difference 95% {np.percentile(b, [2.5, 97.5]).round()}')

"""OMP_NUM_THREADS=1 python3 calc.py [test]   How much of a game survives a change of the player's dice (#97)."""
import csv, os, sys
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
SALTS = ['9070660615722241751', '8976466824328073471', '2657042383574256725', '8795047901523564954']
SEEDS = [l.split()[1] for l in open('orig/research/luck/cross.txt')][4:12]
rng = np.random.default_rng(9797)
NAMES = ['world total R', 'holes H', 'pieces P', 'pairing M=R-H-P', 'R-5.06% published', 'as published 1-H-P, same dice', 'dice 1-R']


def parts(x):
    """x[block, dice, cell]; cells are piece order then hole order: aa ab ba bb. Shares of total variance."""
    B, S, _ = x.shape
    d = x - x.mean((0, 2))[None, :, None]
    y = d.mean(2)
    fix = y.T @ y / (B - 1) / B                      # what centring on the sample mean removes
    m = np.einsum('bsi,bti->stij'.replace('stij', 'st'), d, d) / (4 * B) + fix        # same world
    cross = lambda i, j: (lambda a: (a + a.T) / 2)(np.einsum('bs,bt->st', d[:, :, i], d[:, :, j]) / B) + fix
    h = (cross(0, 2) + cross(1, 3)) / 2
    p = (cross(0, 1) + cross(2, 3)) / 2
    off = ~np.eye(S, dtype=bool)
    t = np.trace(m) / S
    r, H, P = m[off].mean() / t, h[off].mean() / t, p[off].mean() / t
    return np.array([r, H, P, r - H - P, r - .0506, 1 - (np.trace(h) + np.trace(p)) / S / t, 1 - r])


def report(name, x, n=10000):
    b = np.array([parts(x[rng.integers(len(x), size=len(x))]) for _ in range(n)])
    lo, hi = np.percentile(b, [2.5, 97.5], axis=0)
    print(f'{name}: {len(x)} blocks, {x.shape[1]} dice')
    for k, v in enumerate(parts(x)): print(f'  {NAMES[k]:30s} {v:6.1%} [{lo[k]:.1%}, {hi[k]:.1%}]')


def contrast(x):
    """Pairing from the double difference inside a block, free of any mean: between dice over within dice."""
    z = (x[:, :, 0] - x[:, :, 1] - x[:, :, 2] + x[:, :, 3]) / 2
    m = z.T @ z / len(z)
    off = ~np.eye(len(m), dtype=bool)
    return m[off].mean() / parts_total(x), np.trace(m) / len(m) / parts_total(x)


def parts_total(x): return x.var((0, 2)).mean()


if sys.argv[1:] == ['test']:
    out = []
    for _ in range(300):   # known answer: holes 4, pieces 1, pairing 30, dice 65
        g = rng.normal
        h, p = g(0, 2, (80, 1, 2)), g(0, 1, (80, 1, 2))
        x = 186 + h[:, :, [0, 1, 0, 1]] + p[:, :, [0, 0, 1, 1]] + g(0, 30 ** .5, (80, 1, 4)) + g(0, 65 ** .5, (80, 4, 4))
        out.append(parts(x))
    print('truth 35 4 1 30 -- 95 65'); print((np.mean(out, 0) * 100).round(2)); sys.exit()

rows, X = [], []
for s in SEEDS:
    old = [l.strip().split(',') for l in open(f'orig/research/luck/results/cross/kite-{s}.csv')][:10]
    files = [f'games/{d}-{s}.csv' for d in SALTS]
    if not all(map(os.path.exists, files)): print('missing', s); continue
    g = [[l.strip().split(',') for l in open(f)] for f in files] + [old]
    assert all(len(f) == 10 and [int(r[0]) for r in f] == list(range(10)) for f in g)
    X.append(np.array([[r[1:] for r in f] for f in g], float).transpose(1, 0, 2))
    for d, f in zip(SALTS + ['original'], g):
        rows += [[s, r[0], d, c, v] for r in f for c, v in zip(('p0h0', 'p0h1', 'p1h0', 'p1h1'), r[1:])]
with open('games.csv', 'w') as f: csv.writer(f).writerows([['batch', 'block', 'dice', 'cell', 'pieces']] + rows)
X = np.concatenate(X)
print('games', X.size, 'top outs per dice', (X == 999).sum((0, 2)))
for name in ('0', 'first'):
    a = [l.strip() for l in open(f'repeat/{name}.csv')]
    b = [l.strip() for l in open(f'orig/research/luck/results/cross/kite-{SEEDS[0]}.csv' if name == '0' else f'games/{SALTS[0]}-{SEEDS[0]}.csv')][:len(a)]
    print('repeat', name, 'identical', a == b, len(a) * 4, 'games')
ok = (X < 999).all((1, 2)); ok4 = (X[:, :4] < 999).all((1, 2))
x, c = X[ok4], np.minimum(X, 220)
print('mean per dice (last is the original)', X[ok].mean((0, 2)).round(2), 'sd', X[ok].std((0, 2)).round(2))
d = X[ok].mean(2); d = d[:, :4] - d[:, 4:]; print('  minus original', d.mean(0).round(2), 'se', (d.std(0, ddof=1) / len(d) ** .5).round(2))
print('same piece count across dice', np.mean([(x[:, i] == x[:, j]).mean() for i in range(4) for j in range(i)]).round(3))
report('PRIMARY four new dice', x[:, :4])
print('  double difference: pairing that repeats %.1f%%, all pairing %.1f%%' % tuple(100 * v for v in contrast(x[:, :4])))
report('with the original', X[ok])
report('capped at 220, all blocks', c[:, :4])
report('success is 185 or fewer', (X[:, :4] <= 185).astype(float))

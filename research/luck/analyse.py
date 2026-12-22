"""python3 analyse.py cross|trace|judges   Exact definitions are in README.md."""
import glob, json, sys
import numpy as np

rng = np.random.default_rng(0)


def cross(files):
    x = np.array([[int(v) for v in l.split(',')[1:]] for f in files for l in open(f) if l.count(',') == 4 and l.endswith('\n')], float)
    x = x[(x < 999).all(1)]
    def parts(x):
        v = x - x.mean()  # columns: piece order then garbage order, aa ab ba bb
        total = (v ** 2).mean()
        same_pieces = (v[:, 0] * v[:, 1] + v[:, 2] * v[:, 3]).mean() / 2
        same_holes = (v[:, 0] * v[:, 2] + v[:, 1] * v[:, 3]).mean() / 2
        return same_holes / total, same_pieces / total, 1 - (same_holes + same_pieces) / total
    b = np.array([parts(x[rng.integers(len(x), size=len(x))]) for _ in range(4000)])
    print(f'{len(x)} blocks, mean {x.mean():.2f}, sd {x.std():.2f}')
    for k, name in enumerate(('garbage alone', 'pieces alone', 'their meeting')):
        lo, hi = np.percentile(b[:, k], [2.5, 97.5])
        print(f'  {name:14s} {parts(x)[k]:6.1%} [{lo:.1%}, {hi:.1%}]')


def trace(files):
    g = [json.loads(l) for f in files for l in open(f) if l.endswith('\n')]
    g = [x for x in g if x['locks'] < 999]
    n = np.array([x['locks'] for x in g], float)
    z = np.array([[sum(t[k] for t in x['trace']) for k in (1, 2)] for x in g])
    print(f'{len(g)} games, mean {n.mean():.2f}, sd {n.std(ddof=1):.2f}, mean luck {z.mean(0).round(2)} +- {(z.std(0) / len(g) ** .5).round(2)}, sd of luck {z.std(0).round(2)}')
    for name, cols in (('pieces', [0]), ('garbage', [1]), ('both', [0, 1])):
        a = np.empty(len(g))
        for f in range(10):  # slopes always come from the other games
            out = np.arange(len(g)) % 10 == f
            X = np.c_[np.ones((~out).sum()), z[~out][:, cols]]
            w = np.linalg.lstsq(X, n[~out], rcond=None)[0]
            a[out] = n[out] - z[out][:, cols] @ w[1:]
        r = [np.var(a[i]) / np.var(n[i]) for i in rng.integers(len(g), size=(4000, len(g)))]
        print(f'  minus luck in {name:8s} slope {w[1:].round(2)}, mean {a.mean():.2f}, sd {a.std(ddof=1):.2f}, variance left {np.var(a) / np.var(n):.1%} [{np.percentile(r, 2.5):.1%}, {np.percentile(r, 97.5):.1%}]')


def judges(files):
    names = ['Flux, no look ahead', 'Flux, next piece averaged', 'learned, no look ahead', 'learned, next piece averaged']
    x = np.array([[float(v) for v in l.split(',')] for f in files for l in open(f) if l.count(',') == 12 and l.endswith('\n')])
    n, k = len(x), (x.shape[1] - 1) // 3
    pick = rng.integers(n, size=(4000, n))
    fold = np.arange(n) % 10
    print(f'{n} stretches of 185 locks, rows dug {x[:, 0].mean():.2f}, sd {x[:, 0].std(ddof=1):.2f}')
    left = []
    for j in range(k):
        drift, a, b = x[:, 1 + 3 * j:4 + 3 * j].T
        for label, X in (('pieces', a[:, None]), ('both', np.c_[a, b])):
            y = x[:, 0] + drift  # drift is how much the board improved from start to end
            r = np.empty(n)
            for f in range(10):
                w = np.linalg.lstsq(np.c_[np.ones((fold != f).sum()), X[fold != f]], y[fold != f], rcond=None)[0]
                r[fold == f] = y[fold == f] - X[fold == f] @ w[1:]
            left.append((r, y))
            v = [np.var(r[i]) / np.var(y[i]) for i in pick]
            print(f'  {names[j]:29s} {label:6s} slope {w[1:].round(2)}, luck sd {a.std():.2f} {b.std():.2f}, variance left {np.var(r) / np.var(y):.1%} [{np.percentile(v, 2.5):.1%}, {np.percentile(v, 97.5):.1%}]')
    # Every judge on the same stretches, against the first one.
    share = np.array([[np.var(r[i]) / np.var(y[i]) for i in pick] for r, y in left])
    for j in range(1, k):
        d = share[2 * j + 1] - share[1]
        print(f'  {names[j]} minus {names[0]}: {d.mean():+.1%} [{np.percentile(d, 2.5):+.1%}, {np.percentile(d, 97.5):+.1%}]')


if __name__ == '__main__':
    kind, name = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'kite'
    if kind == 'cross':
        first = [f"results/cross/kite-{l.split()[1]}.csv" for l in open('cross.txt')]
        print('first registration, 400 blocks'); cross(first[:8])
        print('all 4,000 blocks'); cross(first)
    elif kind == 'judges':
        for d in ('judges', 'judges_flux'):
            print('player:', {'judges': 'learned', 'judges_flux': 'Flux'}[d])
            judges(sorted(glob.glob(f'results/{d}/*.csv')))
    else:
        {'cross': cross, 'trace': trace}[kind](sorted(glob.glob(f'results/{kind}/{name}-*')))

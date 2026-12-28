"""lucky_words_after.py BOARDS WORDS..     After the registered reading of `lucky_words.py`: the same rules with fewer imagined futures, other tilts, halves of the seeds, and a shuffled control."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lucky import read, price, cls, PACE, LOCKS
W = {tuple(v[:2]): [np.array(x.split(','), float) / 1000 for x in v[2:]] for v in (l.rstrip('\n').split('\t') for f in sys.argv[2:] for l in open(f))}
R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(sys.argv[1])), read([sys.argv[1]]))]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R])
rng = np.random.default_rng(1); B = np.array([np.bincount(rng.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); size = np.bincount(at, minlength=len(seeds))
row = {'WORD': lambda d: [d[0], 1], 'MEAN': lambda d: [d[0], 1, d[1]], 'SOFT': lambda d: [d[0], 1, d[1], d[2]]}
def run(name, futures, T=1.67, said_only=False, shuffle=False, tell='SOFT', soft=None):
    soft = soft or T; D = []; mix = np.random.default_rng(3)
    for s, t, (_, said, x) in R:
        w = W.get((s, t)); w = [v[futures] for v in w] if w else w
        if w and shuffle: k = mix.permutation(len(w) - 1) + 1; w = [w[0]] + [w[j] for j in k]
        D.append([(said[j], w[j].mean() - w[0].mean(), price(w[j], soft) - price(w[0], soft), x[j][2].mean() - x[0][2].mean(), price(x[j][3], T) - price(x[0][3], T)) if len(x[j][2]) == 48 else None for j in range(1, len(said))] if w else [])
    pick = np.zeros(len(R), int); f_ = row[tell]
    for f in range(5):
        P = [(lambda z: np.linalg.lstsq(np.array([f_(d) for d in z]), np.array([d[4] for d in z]), rcond=None)[0])([d for i in np.flatnonzero(at % 5 != f) for d in D[i] if d and cls(d[0]) == c]) for c in range(3)]
        for i in np.flatnonzero(at % 5 == f): pick[i] = int(np.argmin([0.] + [P[cls(d[0])] @ f_(d) if d else np.inf for d in D[i]]))
    g = [np.array([-D[i][j - 1][k] if j else 0. for i, j in enumerate(pick)]) for k in (3, 4)]
    say = lambda g: '%+.2f%% [%+.2f, %+.2f]' % tuple(100 / PACE * v for v in (g.mean(), *np.percentile((B @ np.bincount(at, g, len(seeds))) / (B @ size), [2.5, 97.5])))
    h = at % 2 == 0; print(f'{name:34} another lock on {np.mean(pick > 0):5.1%}: average {say(g[0])}, lucky games {say(g[1])}; even seeds {100 * g[1][h].mean() / PACE:+.2f}%, odd {100 * g[1][~h].mean() / PACE:+.2f}%')
    return D
D = run('SOFT, 96 futures', slice(0, 96)); run('SOFT, first 48', slice(0, 48)); run('SOFT, last 48', slice(48, 96)); run('SOFT, 24', slice(0, 24)); run('SOFT, 12', slice(0, 12))
run('MEAN, first 48', slice(0, 48), tell='MEAN'); run('word alone', slice(0, 96), tell='WORD'); run('SOFT, futures of another lock', slice(0, 96), shuffle=True)
for q in (0.5, 1, 1.35, 2.5): run(f'SOFT, futures tilted {q}', slice(0, 96), soft=q)
run('graded at 1.35, tilted 1.35', slice(0, 96), T=1.35)
for c in range(3):
    z = [d for x in D for d in x if d and cls(d[0]) == c]; A = np.array([row['SOFT'](d) for d in z]); y = np.array([d[4] for d in z]); p = np.linalg.lstsq(A, y, rcond=None)[0]; print(f'class {c}: {len(z)} locks, word {p[0]:.4f}, constant {p[1]:.4f}, mean {p[2]:.4f}, price {p[3]:.4f}')

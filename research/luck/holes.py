"""What garbage and piece order alone say about a game. Usage: python3 holes.py FIT.csv.gz TEST.csv.gz
FIT is 36c561fc:research/paired_eval games (flux, kite, wide, pivot).
TEST is 2aacb765:research/convert_paired_eval games (wide_v0, wide_v2, convert).
Streams come from `luck streams`; the player's choices never change them."""
import csv, gzip, sys
import numpy as np


def load(games, streams):
    n = {}
    for r in csv.DictReader(gzip.open(games, 'rt')):
        if r['status'] == 'finish':
            n.setdefault(r['seed'], {})[r['strategy']] = int(r['pieces'])
    names = sorted({s for v in n.values() for s in v})
    rows = [l.strip().split(',') for l in gzip.open(streams, 'rt')]
    rows = [r for r in rows if len(n.get(r[0], ())) == len(names)]
    holes = np.array([[int(c) for c in r[1]] for r in rows])
    pieces = np.array([['IJLOSTZ'.index(c) for c in r[2]] for r in rows])
    return holes, pieces, {s: np.array([n[r[0]][s] for r in rows], float) for s in names}


def count(x, m):
    out = np.zeros((len(x), m))
    for col in x.T:
        out[np.arange(len(x)), col] += 1
    return out


def garbage(h):
    step = lambda k: np.abs(h[:, k:] - h[:, :-k])
    a, b = h[:, 1:-1] - h[:, :-2], h[:, 2:] - h[:, 1:-1]
    turn = (np.minimum(np.abs(a), 5) - 1) * 10 + (np.minimum(np.abs(b), 5) - 1) * 2 + (a * b > 0)
    return {'column': count(np.abs(2 * h - 9) // 2, 5), 'step to next': count(step(1), 10), 'step to second': count(step(2), 10),
            'step to third': count(step(3), 10), 'both steps': count(turn, 50), 'exact pair': count(h[:, :-1] * 10 + h[:, 1:], 100)}


def order(p):
    p = p[:, :175]  # a fixed length, so that the length of the game does not leak in
    place = np.tile(np.arange(175) % 7, (len(p), 1))
    return {'piece then piece': count(p[:, :-1] * 7 + p[:, 1:], 49), 'piece, any, piece': count(p[:, :-2] * 7 + p[:, 2:], 49),
            'place in bag': count(p * 7 + place, 49), 'three in a row': count(p[:, :-2] * 49 + p[:, 1:-1] * 7 + p[:, 2:], 343)}


def centred(d):
    return sum(v - v.mean() for v in d.values()) / len(d)


def ridge(X, y, l):
    m, s = X.mean(0), X.std(0)
    k = s > 1e-9
    Z = (X[:, k] - m[k]) / s[k]
    w = np.linalg.solve(Z.T @ Z + l * np.eye(k.sum()), Z.T @ (y - y.mean()))
    return lambda Q: (Q[:, k] - m[k]) / s[k] @ w


def penalty(X, y):
    """Chosen inside the fit games, by five folds."""
    f = np.arange(len(y)) % 5
    def score(l):
        p = np.empty(len(y))
        for i in range(5):
            p[f == i] = ridge(X[f != i], y[f != i], l)(X[f == i])
        return np.corrcoef(p, y)[0, 1]
    return max((30, 300, 3000, 20000), key=score)


def per_step(X, y):
    """Extra pieces per occurrence, relative to an average step."""
    X = X - X.mean(0)
    w = np.linalg.lstsq(X, y, rcond=None)[0]
    r = y - X @ w
    return w, np.sqrt(r.var() * np.diag(np.linalg.pinv(X.T @ X)))


fit = load(sys.argv[1], 'data/streams_g4.csv.gz')
test = load(sys.argv[2], 'data/streams_g3.csv.gz')
rng = np.random.default_rng(0)
goal = test[2]['wide_v2']
print(f'{len(fit[0])} fit seeds, {len(test[0])} test seeds')
print('correlation between strategies on the same seed:')
for _, _, d in (fit, test):
    print('  ' + ', '.join(f'{a}-{b} {np.corrcoef(d[a], d[b])[0, 1]:.2f}' for i, a in enumerate(d) for b in list(d)[i + 1:]))
print('share of the V2 Wide variance explained on unseen seeds (sign kept), and correlation:')
gf, gt, of, ot = garbage(fit[0]), garbage(test[0]), order(fit[1]), order(test[1])
sets = [('garbage: ' + k, gf[k], gt[k]) for k in gf] + [('pieces: ' + k, of[k], ot[k]) for k in of]
sets.insert(len(gf), ('garbage: all', np.hstack(list(gf.values())), np.hstack(list(gt.values()))))
sets.append(('pieces: all', np.hstack(list(of.values())), np.hstack(list(ot.values()))))
for name, a, b in sets:
    p = ridge(a, centred(fit[2]), penalty(a, centred(fit[2])))(b)
    c = [np.corrcoef(p[i], goal[i])[0, 1] for i in rng.integers(len(p), size=(1000, len(p)))]
    r, lo, hi = np.corrcoef(p, goal)[0, 1], *np.percentile(c, [2.5, 97.5])
    print(f'  {name:28s} {r * abs(r):6.1%}  {r:+.3f} [{lo:+.3f}, {hi:+.3f}]')
print('extra pieces for each step between holes, fit seeds then test seeds, standard error about 0.02:')
for k in ('step to next', 'step to second'):
    for h, _, d in (fit, test):
        X = garbage(h)[k]
        w, _ = per_step(X, centred({s: v for s, v in d.items() if s != 'wide_v0'}))
        share = X.mean(0) / X.mean(0).sum()
        w = w - (w * share).sum()
        print(f'  {k:15s}', ' '.join(f'{i}:{w[i]:+.2f}' for i in range(10) if share[i] > 0))

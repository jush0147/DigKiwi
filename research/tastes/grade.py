"""grade.py FILE..  |  grade.py walk FILE..     V2 Wide on boards it would not come to by itself, from `tastes`. `walk`: only how the walks differ.
For every taste: how much slower it walks (luck off), how far its boards are from the plain ones, the room in V2 Wide's next lock there (48, 24 and 12 futures, too much of a good look taken off as in #212), and a check of the
ruler: the mean loss of the walker's own locks, as measured on single boards, must equal the pace it gives away (an identity). Walks are resampled whole."""
import sys, gzip, numpy as np
PACE = .535
def load(files):
    B = {}
    for f in files:
        for l in gzip.open(f, 'rt') if f.endswith('.gz') else open(f):
            if not l.endswith('\n'): continue
            v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[12:]]
            B.setdefault((v[0], float(v[1])), []).append(dict(walk=(f, v[2]), locks=int(v[5]), dug=float(v[6]), fair=float(v[7]), cap=int(v[8]), holes=[int(c) for c in v[10]], pick=int(v[11]), sec=float(v[4]),
                word=[float(x[0].split(',')[3]) for x in L], cost=[np.array([float(y) for y in x[1].split(',')]) / 1000 if x[1] else np.zeros(0) for x in L]))
    return B
def look(b):
    g = np.array([[b['cap'] >> (10 * r + c) & 1 for c in range(10)] for r in range(6)]); top = np.where(g.any(0), 6 - g[::-1].argmax(0), 0); return [g.sum(), top.max(), abs(np.diff(top)).sum(), (g * (np.arange(10) - 4.5)).sum() / 10, g[:, b['holes'][0]].sum(), len(b['holes'])]
LOOKS = ('cells', 'height', 'rough', 'side', 'over the hole', 'rows in sight')
class Walks:
    """Sums a walk, resampled whole."""
    def __init__(s, names, seed=1, n=10000): _, s.at = np.unique(['%s/%s' % x for x in names], return_inverse=True); s.k = s.at.max() + 1; s.W = np.random.default_rng(seed).multinomial(s.k, np.ones(s.k) / s.k, n)
    def mean(s, x, w=None): w = np.ones(len(x)) if w is None else w; return (s.W @ np.bincount(s.at, x * w, s.k)) / np.maximum(s.W @ np.bincount(s.at, w, s.k), 1e-9)
def pace(bs, key='fair'):
    """Rows a lock from the last line of every walk; one value a walk with its locks."""
    last = {}
    for b in bs: last[b['walk']] = b if b['walk'] not in last or b['locks'] > last[b['walk']]['locks'] else last[b['walk']]
    v = list(last.values()); return np.array([b[key] for b in v]), np.array([b['locks'] for b in v], float)
def ratio(d, n, seed=1): W = np.random.default_rng(seed).multinomial(len(d), np.ones(len(d)) / len(d), 10000); return d.sum() / n.sum(), (W @ d) / (W @ n)
def room(cost):
    F = max(map(len, cost)); D = [cost[0] - x for x in cost[1:] if len(x) == F]
    if not D or not F: return 0., 0., 0.
    q = np.array([[x[np.arange(F) % 4 == k].mean() for k in range(4)] for x in D] + [[0.] * 4]); return q.sum(1).max() / 4, np.mean([(q[:, i] + q[:, j]).max() / 2 for i in range(4) for j in range(i)]), q.max(0).mean()
say = lambda m, v, a=2.5: '%+.2f%% [%+.2f, %+.2f]' % (m, *np.percentile(v, [a, 100 - a]))
def main(B, walk=False):
    base = B[('plain', 0.)]; F0 = np.array([look(b) for b in base]); p0, P0 = ratio(*pace(base)); print('plain: %.4f rows a lock [%.4f, %.4f]; ' % (p0, *np.percentile(P0, [2.5, 97.5])) + ', '.join(f'{n} {m:.2f} (sd {s:.2f})' for n, m, s in zip(LOOKS, F0.mean(0), F0.std(0))))
    for (h, pull), bs in sorted(B.items(), key=lambda x: (x[0][0] != 'plain', x[0])):
        F = np.array([look(b) for b in bs]); p, P = ratio(*pace(bs), seed=2); d = 100 * (p / p0 - 1); D = 100 * (P / P0 - 1); print(f'{h}:{pull:g}: {len(bs)} boards, {len({b["walk"] for b in bs})} walks, another lock than V2 Wide on {np.mean([b["pick"] > 0 for b in bs]):.0%}; pace {say(d, D)}; boards moved, in sd: ' + ' '.join(f'{n} {x:+.1f}' for n, x in zip(LOOKS, (F.mean(0) - F0.mean(0)) / F0.std(0))))
        if walk: continue
        w = Walks([b['walk'] for b in bs]); R = np.array([room(b['cost']) if len(b['cost']) > 1 else (0,) * 3 for b in bs]) * 100 / PACE; y = (8 * R[:, 0] - 6 * R[:, 1] + R[:, 2]) / 3; v = w.mean(y)
        loss = np.array([(b['cost'][b['pick']] - b['cost'][0]).mean() if b['pick'] > 0 else 0. for b in bs]) * 100 / PACE; print(f'    room in the next lock {say(y.mean(), v)}, for eight tastes at once {say(y.mean(), v, .3125)}; ruler: the taste costs {say(loss.mean(), w.mean(loss))} by single boards, {say(-d, -D)} by the walks; {np.mean([b["sec"] for b in bs]):.0f} s a board')
if __name__ == '__main__': w = sys.argv[1] == 'walk'; main(load(sys.argv[1 + w:]), w)

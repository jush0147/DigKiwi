"""lucky_words.py BOARDS WORDS..     Can V2 Wide's own 96 imagined futures of a lock, averaged in favour of the good ones, find the lock for a lucky game without any play? BOARDS is the output of
`lucky_boards`, WORDS that of `lucky_words`. By four fifths of the seeds a rule is learned from the word and those futures; on the other fifth its choice is priced as in `lucky.py`, by futures of
V2 Wide's own kind played on, luck left in. MEAN sees the word and the mean of the futures, SOFT also their price -log(mean(exp(-T c)))/T; BARE learns nothing and takes the lowest price."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from lucky import read, price, cls, PACE, LOCKS
def main(boards, words, T=1.67):
    W = {tuple(v[:2]): [np.array(x.split(','), float) / 1000 for x in v[2:]] for v in (l.rstrip('\n').split('\t') for f in words for l in open(f))}
    R = [(v[0], v[1], r) for v, r in zip((l.split('\t', 2) for l in open(boards)), read([boards]))]; seeds = sorted({r[0] for r in R}); at = np.array([seeds.index(r[0]) for r in R]); D = []
    for s, t, (_, said, x) in R:
        w = W.get((s, t)); assert (w is None) == (len(said) < 2) and (w is None or len(w) == len(said)), (s, t)
        D.append([(said[j], w[j].mean() - w[0].mean(), price(w[j], T) - price(w[0], T), x[j][2].mean() - x[0][2].mean(), price(x[j][3], T) - price(x[0][3], T)) if len(x[j][2]) == 48 else None for j in range(1, len(said))] if w else [])
    pick = {n: np.zeros(len(R), int) for n in ('MEAN', 'SOFT', 'BARE')}; row = {'MEAN': lambda d: [d[0], 1, d[1]], 'SOFT': lambda d: [d[0], 1, d[1], d[2]]}
    for n in pick:
        for f in range(5):
            if n != 'BARE': P = [(lambda z: np.linalg.lstsq(np.array([row[n](d) for d in z]), np.array([d[4] for d in z]), rcond=None)[0])([d for i in np.flatnonzero(at % 5 != f) for d in D[i] if d and cls(d[0]) == c]) for c in range(3)]
            for i in np.flatnonzero(at % 5 == f): pick[n][i] = int(np.argmin([0.] + [(d[2] if n == 'BARE' else P[cls(d[0])] @ row[n](d)) if d else np.inf for d in D[i]]))
    r = np.random.default_rng(1); B = np.array([np.bincount(r.integers(0, len(seeds), len(seeds)), minlength=len(seeds)) for _ in range(4000)]); size = np.bincount(at, minlength=len(seeds))
    gain = lambda n, k: np.array([-D[i][j - 1][k] if j else 0. for i, j in enumerate(pick[n])]); say = lambda g: (g.mean(), *np.percentile((B @ np.bincount(at, g, len(seeds))) / (B @ size), [2.5, 97.5]))
    pct = lambda v: f'{100 * v[0] / PACE:+.2f}% [{100 * v[1] / PACE:+.2f}, {100 * v[2] / PACE:+.2f}]'; times = lambda v: '%.2f [%.2f, %.2f]' % tuple(np.exp(T * LOCKS * x) for x in v)
    z = [d for x in D for d in x if d]; print(f'{len(R)} boards of {len(seeds)} seeds; corr with the true lucky price: word %.2f, mean of the futures %.2f, their price %.2f' % tuple(np.corrcoef([d[k] for d in z], [d[4] for d in z])[0, 1] for k in range(3)))
    for n in pick: print(f'  {n:4} another lock on {np.mean(pick[n] > 0):5.1%}: saves {pct(say(gain(n, 3)))} on average, {pct(say(gain(n, 4)))} in lucky games = {times(say(gain(n, 4)))} times')
    print(f'  SOFT over MEAN in lucky games {pct(say(gain("SOFT", 4) - gain("MEAN", 4)))}, other lock on {np.mean(pick["SOFT"] != pick["MEAN"]):.1%}')
if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])

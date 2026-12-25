"""evaluate.py TEST_CSV.. [--old RESTART_VALUE]   The frozen table of deploy/give-up.json against today's Bound. Written before the test seeds were drawn.
CSV: seed,rows,locks,proof locks for 159 161 167 170 172 175,rows dug after 7, 14, .. locks"""
import glob, json, sys
import numpy as np
T = [159, 161, 167, 170, 172, 175]; table = json.load(open('../../deploy/give-up.json')); rng = np.random.default_rng(5)
def slow(trail, t):
    return next((table['first'] + 7 * i for i, need in enumerate(table['rows'][str(t)]) if (i + 3) < len(trail) and trail[i + 3] < need), 999)
def time(locks, start, pace=4.): return np.maximum(10., start + np.asarray(locks) / pace)
if __name__ == '__main__':
    old = sys.argv.index('--old') if '--old' in sys.argv else len(sys.argv)
    G = [l.strip().split(',') for f in sys.argv[1:old] for l in open(f)]
    bad = [g[0] for g in G if g[1] != '100']; G = [g for g in G if g[1] == '100']
    locks = np.array([int(g[2]) for g in G]); proof = np.array([[int(x) for x in g[3].split()] for g in G]); trails = [[int(x) for x in g[4].split()] for g in G]
    print(f'{len(G)} games, not finished {len(bad)}, mean {locks.mean():.2f}, at most ' + ', '.join(f'{t}: {(locks <= t).sum()}' for t in T))
    for j, t in enumerate(T):
        s = np.array([slow(x, t) for x in trails]); p = np.minimum(np.where(proof[:, j] == 0, 999, proof[:, j]), np.minimum(locks, t)); hit = locks <= t; kept = hit & (s >= locks); wrong = hit & (p < locks)
        assert not wrong.any(), 'the proof stopped a game that made it'
        q = np.minimum(p, s)
        if hit.sum() < 5: print(f'target {t}: {hit.sum()} hits, too few; time {time(p, 2).mean():.1f} -> {time(q, 2).mean():.1f} s'); continue
        for start in (2., 1.5, 3.):
            a, b = time(p, start), time(q, start); r = kept.sum() / hit.sum() * a.mean() / b.mean(); i = rng.integers(0, len(G), (4000, len(G)))
            with np.errstate(divide='ignore', invalid='ignore'): R = kept[i].sum(1) / hit[i].sum(1) * a[i].mean(1) / b[i].mean(1)
            lo, hi = np.nanpercentile(R, (2.5, 97.5))
            print(f'target {t}, {start:g} s to start: {hit.sum()} hits, keeps {kept.sum()} ({100 * kept.mean() / hit.mean():.0f}%), a game takes {a.mean():.1f} -> {b.mean():.1f} s, left at lock {np.median(q):.0f}; hits per hour x{r:.2f} [{lo:.2f}, {hi:.2f}]' + ('  -> ' + ('in the console' if lo > 1.3 else 'not worth it' if hi < 1.3 else 'undecided') if (t, start) == (172, 2.) else ''))
    if old < len(sys.argv):
        W = [json.loads(l) for f in glob.glob(sys.argv[old + 1] + '/results/systems/*.jsonl') for l in open(f)]
        for t in (159, 161):
            w = [x for x in W if x['locks'] <= t]; k = sum(x['mass'] for x in w if slow([y[0] for y in x['trail']], t) == 999); print(f'record games of the older player within {t}: the table keeps {100 * k / sum(x["mass"] for x in w):.0f}%')

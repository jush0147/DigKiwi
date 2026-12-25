"""missed.py RESULTS   Frozen before the data. What a player loses by never trying the first locks it rates badly."""
import collections, glob, re, sys
import numpy as np
rng = np.random.default_rng(5)
def best(x, on=None):
    y = x if on is None else on; i = x.argmax(0); return (np.take_along_axis(y, i[None], 0)[0] - y[0]).mean()
def slip(x):  # locks by futures; the first row is the player's own
    m = x.shape[1] // 2; h = np.stack([x[:, :m].mean(1), x[:, m:].mean(1)], 1); half, cross = best(h), best(h, h[:, ::-1]); return (half + cross) / 2, half, cross
R = [float(re.search(r'rows/lock ([\d.]+)', l)[1]) for f in glob.glob(sys.argv[1] + '/lucky-*/rate-f.txt') + glob.glob(sys.argv[1] + '/slips-*/rate-f.txt') for l in open(f) if 'rows/lock' in l]
assert R; rate = np.mean(R); print(f'the player digs {rate:.5f} rows a lock ({len(R)} runs)')
for arm, name in (('far', 'only locks rated more than 0.8 rows worse'), ('all', 'every lock (control)')):
    B = collections.defaultdict(list)
    for f in sorted(glob.glob(sys.argv[1] + f'/missed-*/{arm}.csv')):
        for l in open(f):
            v = l.rstrip('\n').split(',')
            if len(v) == 9: B[int(v[0]), int(v[1])].append((int(v[2]), int(v[3]), float(v[5]), float(v[6]), [[float(y) for y in x.split()] for x in v[7:9]]))
    if not B: continue
    seeds, at = np.unique([k[0] for k in B], return_inverse=True); n = np.bincount(at); I = rng.integers(0, len(seeds), (4000, len(seeds)))
    print(f'{name}: {len(B)} boards from {len(seeds)} starts, {np.mean([v[0][0] for v in B.values()]):.1f} first locks a board, {np.mean([v[0][1] for v in B.values()]):.1f} of them tried')
    for k, locks in ((1, 24), (0, 12)):
        S = np.array([slip(np.array([x[4][k] for x in v])) if len(v) > 1 else (0, 0, 0) for v in B.values()]) / rate * 100
        T = np.stack([np.bincount(at, S[:, j], len(seeds)) for j in range(3)], 1); c = np.percentile(T[I].sum(1) / n[I].sum(1)[:, None], (2.5, 97.5), 0); m = S.mean(0)
        print(f'  {locks} locks: loss {m[0]:.2f}% [{c[0, 0]:.2f}, {c[1, 0]:.2f}], chosen and paid on the same half {m[1]:.2f}, on the other half {m[2]:.2f} [{c[0, 2]:.2f}, {c[1, 2]:.2f}]')
        if k == 1 and arm == 'far': print('    -> ' + ('overlooked locks do not explain the gap' if c[1, 0] < .5 else 'a real blind spot' if c[0, 0] > 1 else 'undecided'))
        if k == 1 and arm == 'all': print('    -> ' + ('the screen itself overlooks good locks: no conclusion from "do not explain"' if c[1, 0] < 1.75 else 'the control finds what #135 found'))
    D = [(x[3], np.mean(x[4][1]) - np.mean(v[0][4][1]), x[2]) for v in B.values() for x in v[1:]]
    for lo, hi in ((-99, -.6), (-.6, -.3), (-.3, 0), (0, 99)):
        d = [x[1] for x in D if lo <= x[0] < hi]
        if d: print(f'    first test {lo:+.1f} to {hi:+.1f}: {len(d)} locks, on fresh futures {np.mean(d):+.3f} rows, better than the choice {np.mean(np.array(d) > 0) * 100:.0f}%')

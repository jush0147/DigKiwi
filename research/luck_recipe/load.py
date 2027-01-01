"""load.py: reads `trial_steps`. For every lock but V2 Wide's own, per future: the gap of its trial to the own lock's with the luck left in, and the gaps of every step."""
import numpy as np, json
PACE = .535
def boards(f): return {tuple(p[:2]): ([float(x.split(',')[3]) for x in p[2].split(';')], json.loads(p[4])) for p in (l.rstrip('\n').split('\t') for l in open(f))}
def steps(f):
    """(seed, lock number) -> {place: (raw, piece luck, hole luck, look)}, the last three with five columns; steps of a lost trial are 0"""
    for l in open(f):
        s, t, *x = l.rstrip('\n').split('\t'); d = {}
        for y in x:
            j, v = y.split('='); rows = [np.array(z.split(','), float) for z in v.split(';')]; A = np.zeros((len(rows), 5, 4)); raw = np.zeros(len(rows))
            for i, z in enumerate(rows): n = len(z) // 4; A[i, :n] = z[:-1].reshape(n, 4); raw[i] = PACE * n - A[i, :, 0].sum() + z[-1] / 1000
            d[int(j)] = raw, A[:, :, 1] / 1000, A[:, :, 2] / 1000, np.cumsum(PACE - A[:, :, 0], 1) + A[:, :, 3] / 1000
        yield (s, t), d

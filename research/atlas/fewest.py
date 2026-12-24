"""fewest.py RESULTS LEGAL.jsonl  (RESULTS is research/batch/results of the batch branch, LEGAL is
research/info_horizon/results.jsonl of Neon's study #115)
Fewest pieces per seed with everything known, against what a legal player needed on the same seed."""
import sys, json, glob, numpy as np

def csv(pattern):
    d = {}
    for f in glob.glob(f'{sys.argv[1]}/{pattern}'):
        for l in open(f):
            x = l.split(',')
            if x[0].isdigit(): d[x[0]] = int(x[1])
    return d

legal = {}
for l in open(sys.argv[2]):
    x = json.loads(l); legal.setdefault(x['arm'], {})[x['seed']] = x['pieces']
arms = {f'atlas {n}': csv(f'fewest-*/fewest-{n}.csv') for n in (100000, 300000, 1000000)}
arms |= {f'beam {w}': csv(f'known-*/beam-{w}.csv') for w in (600, 6000, 60000, 240000)}
arms = {k: v for k, v in arms.items() if v}
seeds = sorted(set.intersection(*[set(v) for v in arms.values()]) & set(legal['legal']))
get = lambda d: np.array([d[s] for s in seeds], float)
arms = {k: get(v) for k, v in arms.items()}
arms['lower of all'] = np.min(list(arms.values()), 0)
L = get(legal['legal'])
rng = np.random.default_rng(1)
at = rng.integers(0, len(seeds), (10000, len(seeds)))
print(len(seeds), 'seeds')
def line(k, v):
    c = [np.corrcoef(v[i], L[i])[0, 1] for i in at] if v is not L else [1.]
    lo, hi = np.percentile(v[at].mean(1), (2.5, 97.5))
    print(f'{k:14} mean {v.mean():.2f} [{lo:.2f}, {hi:.2f}] sd {v.std(ddof=1):.2f} from {v.min():.0f} to {v.max():.0f}, at most 157: {(v <= 157).mean():.3f}, '
          f'with legal {np.corrcoef(v, L)[0, 1]:+.2f} [{np.percentile(c, 2.5):+.2f}, {np.percentile(c, 97.5):+.2f}]')
line('legal', L)
for k in ('hole_inf', 'piece', 'both'): line(k, get(legal[k]))
for k, v in arms.items(): line(k, v)
names = list(arms)
print('between the two methods:', {(a, b): round(float(np.corrcoef(arms[a], arms[b])[0, 1]), 2) for a in names if a.startswith('atlas') for b in names if b.startswith('beam')})

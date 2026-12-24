"""luck.py AREA_CSV FEWEST_CSV SEED_HOLES_CSV  Does the three-row bound of a game explain its fewest locks?"""
import csv, sys, numpy as np
rng = np.random.default_rng(1)
area = {}
for l in open(sys.argv[1]): s, d, v = l.split(','); area.setdefault(s, {})[int(d)] = int(v)
F = list(csv.DictReader(open(sys.argv[2])))
holes = {}
for l in open(sys.argv[3]):
    p = l.strip().split(',')
    if p[0].isdigit(): holes[p[0]] = [int(c) for c in p[-1]]
def crowd(h): h = np.array(h); return (abs(np.diff(h)) == 1).sum() + (h[2:] == h[:-2]).sum()
def r2(X, y):
    X = np.column_stack([np.ones(len(y)), X]); e = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]; return 1 - e.var() / y.var()
def ci(X, y):
    X = np.asarray(X, float).reshape(len(y), -1); b = [r2(X[i], y[i]) for i in rng.integers(0, len(y), (4000, len(y)))]
    return '%.3f [%.3f, %.3f]' % (r2(X, y), *np.percentile(b, [2.5, 97.5]))
S = [r['seed'] for r in F]; A = np.array([area[s][100] for s in S], float)
print(len(S), 'seeds; three-row bound mean %.2f sd %.2f, range %d to %d' % (A.mean(), A.std(), A.min(), A.max()))
have = [s in holes for s in S]; C = np.array([crowd(holes[s]) if s in holes else np.nan for s in S])
for col in ('beam_240000', 'atlas_1000000', 'legal_neon115'):
    y = np.array([float(r[col]) for r in F]); print(col, 'bound', ci(A, y), ' crowding', ci(C, y) if all(have) else sum(have), ' both', ci(np.column_stack([A, C]), y) if all(have) else '', ' slope %.3f' % np.polyfit(A, y, 1)[0])

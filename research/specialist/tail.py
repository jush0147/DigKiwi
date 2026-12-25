"""tail.py BATCH_RESULTS   Whole 100-row games: is the lead of the better player as large in its luckiest games as on average? Frozen before the run."""
import contextlib, glob, io, math, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace('tail.py', 'kept.py')).read())
CUT = dict(a=180, c=176, f=172); rng = np.random.default_rng(11); X = {}
for a in CUT:
    P = []  # per file: games, sum of locks before the last rows, extra locks of the EVERY-th games, tail counts
    extra = []
    for f in sorted(glob.glob(f'{sys.argv[1]}/tail-*/{a}.csv')):
        text = [l.strip() for l in open(f)]; late = [tuple(map(int, l.split()[1:])) for l in text if l.startswith('all')]; F = [tuple(map(int, l.split(','))) for l in text if not l.startswith('all')]
        n = sum(k for _, k in late); lost = [x for x in F if x[3] == 999]; done = [x for x in F if x[3] < 999]
        extra += [x[3] - x[1] - x[2] for x in done]; r = [x[3] - x[1] for x in done if x[0] % 64 == 0]
        P.append([n, sum(l * k for l, k in late), sum(r), len(r), len(lost)] + [sum(x[3] == m for x in done) for m in range(150, CUT[a] + 1)])
    X[a] = np.array(P, float); t = X[a].sum(0)
    print(f'{a} {NAMES[a]:26} games {t[0]:.0f}, not finished {t[4]:.0f}, mean {t[1] / t[0] + t[2] / t[3]:.3f}, fewest extra locks in the last rows {min(extra)} (must stay above 3), ' + ' '.join(f'<={m}: {t[5:m - 144].sum():.0f}' for m in range(CUT[a] - 13, CUT[a] + 1, 2)))
def quantile(t, a, p):
    c = np.log(np.maximum(np.cumsum(t[5:]), 1e-9) / t[0]); assert c[-1] >= math.log(p), 'CUT is too low'; return 150 + .5 + np.interp(math.log(p), np.maximum.accumulate(c), np.arange(len(c)))
def slope(t, a, p): return math.log(4) / (quantile(t, a, 2 * p) - quantile(t, a, p / 2))
def theta(one):
    lo, hi = .3, 3.
    for _ in range(40): m = (lo + hi) / 2; lo, hi = (m, hi) if curve(gf, yf)[0](m) < one else (lo, m)
    return lo
def mean(t): return t[1] / t[0] + t[2] / t[3]
def theory(a, one, q):
    t = theta(one); ga = G[a].mean(); return q * (1 - curve(ga, [L[a, x].mean() for x in T])[0](t) / curve(gf, yf)[0](t)) / (100 / ga - 100 / gf)
for p in (1e-3, 3e-4, 1e-4):
    tf = X['f'].sum(0); one = slope(tf, 'f', p); print(f'one game in {1 / p:.0f}: f needs {quantile(tf, "f", p):.2f} pieces, one piece fewer is {math.exp(one):.2f} times rarer (theta {theta(one):.2f})')
    for a in 'ac':
        ta = X[a].sum(0); k = (quantile(ta, a, p) - quantile(tf, 'f', p)) / (mean(ta) - mean(tf)); B2 = []
        for _ in range(2000):
            u, v = (X[z][rng.integers(0, len(X[z]), len(X[z]))].sum(0) for z in (a, 'f')); B2.append((quantile(u, a, p) - quantile(v, 'f', p)) / (mean(u) - mean(v)))
        lo, hi = np.percentile(B2, (2.5, 97.5)); print(f'   {a}: behind by {mean(ta) - mean(tf):.2f} pieces on average, {quantile(ta, a, p) - quantile(tf, "f", p):.2f} here; kept {k:.2f} [{lo:.2f}, {hi:.2f}]; endless games say {theory(a, one, quantile(tf, "f", p)):.2f}' + (' -> ' + ('discount in real games' if hi < .85 else 'no discount' if lo > .85 else 'undecided') if (a, p) == ('a', 1e-3) else ''))

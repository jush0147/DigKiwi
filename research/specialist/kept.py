"""kept.py BATCH_RESULTS   How much of an average advantage is left in record-deep games of the real engine? Frozen before the run."""
import glob, re, sys, math
import numpy as np
NAMES = dict(a='width 16', c='width 64', d='width 256', e='width 64, next averaged', g='width 256, next averaged, small value', f='width 256, next averaged')
rng = np.random.default_rng(7); SPEED = 100 / 156
def rates(arm):
    where = 'lucky' if arm == 'g' else 'slips'
    r = [float(re.search(r'rows/lock ([\d.]+)', l)[1]) for f in glob.glob(f'{sys.argv[1]}/{where}-*/rate-{arm}.txt') for l in open(f) if 'rows/lock' in l]
    return np.array(r)
D = {}
for f in glob.glob(sys.argv[1] + '/lucky-*/lucky.txt'):
    for l in open(f):
        v = l.split(); arm, x = v[0], v[1].split(',')
        D.setdefault((arm, float(x[1])), {})[int(x[3])] = [float(y) for y in x[4:8]]
T = sorted({t for _, t in D})
def draw(x): return x[rng.integers(0, len(x), (4000, len(x)))].mean(1)
G = {a: rates(a) for a in NAMES}; L = {}
for a in NAMES:
    print(f'{a} {NAMES[a]:38} plain rate {G[a].mean():.5f} ({len(G[a])} runs), {100 / G[a].mean():.2f} pieces per 100 rows')
    for t in T:
        x = np.array(list(D[a, t].values())); L[a, t] = x[:, 0]
        print(f'    theta {t}: growth {x[:, 0].mean():.5f} +- {x[:, 0].std(ddof=1) / len(x) ** .5:.5f}, rows per lock on the surviving line {x[:, 1].mean():.4f}, useful copies {x[:, 2].mean():.2f}, boxed in {x[:, 3].sum():.0f}, {len(x)} seeds')
# The speed at theta is the slope of the growth. A cubic through 0 (value 0, slope = plain rate) and the four points.
def curve(g, y):
    A = np.array([[t ** 2, t ** 3, t ** 4] for t in T]); c, *_ = np.linalg.lstsq(A, np.array(y) - g * np.array(T), rcond=None)
    return lambda t: g * t + c[0] * t ** 2 + c[1] * t ** 3 + c[2] * t ** 4, lambda t: g + 2 * c[0] * t + 3 * c[1] * t ** 2 + 4 * c[2] * t ** 3
def record(g, y):
    grow, speed = curve(g, y); lo, hi = 0., 3.
    for _ in range(40):
        m = (lo + hi) / 2; lo, hi = (m, hi) if speed(m) < SPEED else (lo, m)
    return lo, grow(lo), lo * SPEED - grow(lo)
gf = G['f'].mean(); yf = [L['f', t].mean() for t in T]; star, one, depth = record(gf, yf)
print(f'record speed {SPEED:.4f}: theta* {star:.3f}, one piece is worth {one:.3f} in log odds (#139: 1.07 [0.98, 1.16]), exponent per lock {depth:.4f}')
B = {a: draw(G[a]) for a in NAMES}; H = {k: draw(v) for k, v in L.items()}
def kept(a, t, g, gf, y, yf): return (1 - y / yf) / (1 - g / gf)
under = over = 0
for a in NAMES:
    if a == 'f': continue
    out = []
    for t in T:
        c = kept(a, t, B[a], B['f'], H[a, t], H['f', t]); out.append((kept(a, t, G[a].mean(), gf, L[a, t].mean(), L['f', t].mean()), *np.percentile(c, (2.5, 97.5))))
    i = max(0, min(len(T) - 2, np.searchsorted(T, star) - 1)); w = (star - T[i]) / (T[i + 1] - T[i])
    at = lambda f: (1 - w) * f(T[i]) + w * f(T[i + 1])
    c = at(lambda t: kept(a, t, B[a], B['f'], H[a, t], H['f', t])); m = at(lambda t: kept(a, t, G[a].mean(), gf, L[a, t].mean(), L['f', t].mean())); lo, hi = np.percentile(c, (2.5, 97.5))
    under += hi < .7; over += lo > .85; gap = 1 - G[a].mean() / gf
    print(f'{a} {NAMES[a]:38} slower on average by {100 * gap:.2f}%  kept by theta: ' + '  '.join(f'{t}: {x[0]:.2f} [{x[1]:.2f}, {x[2]:.2f}]' for t, x in zip(T, out)))
    print(f'    kept at theta* {m:.2f} [{lo:.2f}, {hi:.2f}]: f is ahead x{math.exp(156 * m * gap * one):.1f} in record odds, a plain shift says x{math.exp(156 * gap * one):.1f}')
print(f'below 0.7: {under} of 5, above 0.85: {over} of 5 ->', 'the shift does not hold' if under >= 4 else 'the shift holds' if over >= 4 else 'undecided')

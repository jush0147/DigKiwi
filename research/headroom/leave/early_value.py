"""early_value.py RESULTS     What a better estimate of the final count is worth for leaving games, and whether the present one has a flaw that is free to mend. After the fact, offline. 5 s between starts, 2 s to start, 4 PPS.
1. By the model: DV of variance known sooner, at the start only (it would else be learned over the next 20 locks) or all game long (taken from the last locks).
2. On stored games (1,000 ordinary, real hits of at most 172 and 175): an estimate that PEEKS L locks ahead, which no player can. The line is solved anew for it.
3. The change of the estimate over the next 30 locks, on its own last changes and its parts: what is predictable is what smoothing could add. Standard errors by games."""
import sys, glob, gzip, os, numpy as np
from math import erf
R = sys.argv[1]; L = os.path.dirname(os.path.abspath(__file__)); H = .1; x = np.arange(700) * H + 145; S0, V = .655, .2073; A, B, C = -8.126, 1.8588, 1.286; M, SD = 183.36, .81
norm = lambda z: .5 * (1 + erf(z / 2 ** .5))
def solve(T, dv=0., how='start', floor=5.):
    v = np.full(T, V * 100 / T); s0 = S0
    if how == 'start': v[:20] -= dv / 20
    else:
        left = dv
        for i in reversed(range(T)): c = min(left, v[i] * .999); v[i] -= c; left -= c
    ks = []
    for a in v: s = max(a, 1e-4) ** .5; w = np.arange(-int(5 * s / H) - 1, int(5 * s / H) + 2) * H; k = np.exp(-w * w / 2 / s / s); ks.append(k / k.sum())
    end = np.array([norm((T + .5 - g) / s0 ** .5) for g in x]); p0 = np.exp(-(x - M) ** 2 / 2 / (SD ** 2 + dv)); p0 /= p0.sum(); ah = lambda y, k: np.convolve(np.pad(y, len(k) // 2, mode='edge'), k, 'valid')
    def run(l):
        P, t = end.copy(), np.zeros_like(x); cut = []
        for n in reversed(range(T)):
            P, t = ah(P, ks[n]), ah(t, ks[n]) + .25 - max(0., min(.25, floor - 2 - n * .25)); go = P >= l * t; P, t = P * go, t * go; cut.append(x[go].max() if go.any() else 0.)
        return (P * p0).sum(), (t * p0).sum() + floor, cut[::-1]
    a, b = 0., 1.
    while b > a * 1.0005 + 1e-30:
        m = (a * b) ** .5 if a else b / 4; P, t, _ = run(m)
        if P > m * t: a = m
        else: b = m
    P, t, cut = run(a); return P / t, P / norm((T + .5 - M) / (S0 + V * 100 + SD ** 2) ** .5), t, np.array([c if c < 214 else np.inf for c in cut])
print('1. the model')
for T in (165, 160):
    b = solve(T)[0]; print(f'target {T}, x hits an hour:', '; '.join(f'{how} ' + ', '.join(f'{dv}: {solve(T, dv, how)[0] / b:.3f}' for dv in (.1, .25, .5, 1., 2.)) for how in ('start', 'all game')))
G = {}
for f in glob.glob(R + '/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f, 'rt'): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(i), int(r), float(c)))
rows = lambda k: [l.strip().split(',') for l in open(f'{L}/{k}.txt')]
some = [s for s, _ in rows('some') if s in G]; good = [s for s, n in rows('good') if s in G and G[s][0] == int(n)]; Z = {}
for s in {*some, *good}: a = np.array(G[s][1]); Z[s] = (a[:, 0] + A + B * a[:, 1] + C * a[:, 2], a[:, 2], G[s][0])
rng = np.random.default_rng(1); print('2. an estimate that peeks (clairvoyant), stored games')
for T in (172, 175):
    hit = [s for s in good if Z[s][2] <= T]; I = rng.integers(0, len(some), (4000, len(some))); K = rng.integers(0, len(hit), (4000, len(hit))); base = None
    for q in (0, 4, 8, 16):
        cut = solve(T, V * 100 / T * q, 'all game')[3]
        def leave(s):
            e, _, N = Z[s]; e = np.r_[e, np.full(q, N)][q:][:T]; o = np.flatnonzero(e > cut[:len(e)]); return int(o[0]) if len(o) else 999
        k = np.array([leave(s) >= Z[s][2] for s in hit]) * 1.; t = np.maximum(5, 2 + np.minimum([min(leave(s), Z[s][2]) for s in some], T) / 4); base = base or (k, t)
        v = (k.mean() / t.mean()) / (base[0].mean() / base[1].mean()); W = k[K].mean(1) / t[I].mean(1) / (base[0][K].mean(1) / base[1][I].mean(1))
        print(f'target {T}, {len(hit)} hits, {q:2d} locks ahead (about {V * 100 / T * q:.2f}): keeps {k.mean():.0%}, {t.mean():.1f} s a try, x{v:.2f} [{np.percentile(W, 2.5):.2f}, {np.percentile(W, 97.5):.2f}]; by the model x{solve(T, V * 100 / T * q, "all game")[0] / solve(T)[0]:.2f}', flush=True)
print('3. what the estimate itself gives away, 30 locks on, ordinary games')
for lo, hi in ((8, 25), (8, 120)):
    F, Y, g = [], [], []
    for j, s in enumerate(some):
        e, c, N = Z[s]
        for i in range(lo, min(hi, len(e) - 31)): F.append([1, e[i] - e[i - 1], e[i - 1] - e[i - 2], e[i - 2] - e[i - 4], e[i - 4] - e[i - 8], c[i]]); Y.append(e[i + 30] - e[i]); g.append(j)
    F, Y = np.array(F), np.array(Y); b = np.linalg.lstsq(F, Y, rcond=None)[0]; u = Y - F @ b; Q = np.linalg.inv(F.T @ F); S = np.zeros((len(some), 6)); np.add.at(S, g, F * u[:, None]); se = np.sqrt(np.diag(Q @ (S.T @ S) @ Q))
    print(f'locks {lo}-{hi - 1}:', ', '.join(f'{n} {p:+.2f} ({w:.2f})' for n, p, w in zip(('const', 'last change', '2nd', '3-4', '5-8', 'cost'), b, se)), f'| variance of the change {Y.var():.2f}, predicted {(F @ b).var():.2f}')

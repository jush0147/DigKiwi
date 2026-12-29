"""lead.py RESULTS     Where the lead of the good games comes from: at every ninth row, how much of it is rows already dug and how much a better board. RESULTS holds leave-trace-*/trace.csv.gz (a game, its total, locks placed, rows left, V2's price of the board).
Expected total = locks + A * rows left + B * price (the fit of #330). 95% by whole games."""
import glob, gzip, os, sys, numpy as np
A, B = 1.8588, 1.286; H = os.path.dirname(os.path.abspath(__file__)) + '/../headroom/leave/'; G = {}
for f in glob.glob(sys.argv[1] + '/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f, 'rt'): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(i), int(r), float(c)))
G = {s: (n, np.array(x)) for s, (n, x) in G.items()}; was = {k: int(v) for k, v in (l.strip().split(',') for f in ('good.txt', 'some.txt') for l in open(H + f))}; some = [l.split(',')[0] for l in open(H + 'some.txt')]
ROWS = [99, 90, 81, 72, 63, 54, 45, 36, 27, 18, 9]
def at(s):
    x = G[s][1]; o = []
    for R in ROWS: i = int(np.flatnonzero(x[:, 1] <= R)[0]) if (x[:, 1] <= R).any() else len(x) - 1; o.append((x[i, 0] + A * x[i, 1], x[i, 2]))
    return o
rng = np.random.default_rng(1); O = np.array([at(s) for s in some]); print(len(some), 'ordinary games, mean', round(np.mean([G[s][0] for s in some]), 2))
for T in (175, 172, 170):
    good = [s for s in G if G[s][0] <= T and was[s] == G[s][0]]; X = np.array([at(s) for s in good]); lead = np.mean([G[s][0] for s in some]) - np.mean([G[s][0] for s in good]); print(f'\n<= {T}: {len(good)} games, ahead by {lead:.2f} pieces at the end\nrows left   dug already (pieces)     better board (pieces)    board share   price of the board, good / ordinary (sd)   lead gained since the last')
    bs = [(X[rng.integers(0, len(X), len(X))].mean(0), O[rng.integers(0, len(O), len(O))].mean(0)) for _ in range(4000)]; last = 0
    for k, R in enumerate(ROWS):
        d = O[:, k].mean(0) - X[:, k].mean(0); D = np.array([o[k] - x[k] for x, o in bs]); f = lambda v, V: '%+.2f [%+.2f, %+.2f]' % (v, *np.percentile(V, [2.5, 97.5])); t = d[0] + B * d[1]
        print(f'{R:5d}   {f(d[0], D[:, 0]):24s} {f(B * d[1], B * D[:, 1]):24s} {100 * B * d[1] / t:6.0f}%   {X[:, k, 1].mean():.2f} / {O[:, k, 1].mean():.2f} ({O[:, k, 1].std():.2f}), {-d[1] / O[:, k, 1].std():+.2f} sd   {t - last:+.2f}'); last = t
# How often a good game stands on a board that is good for ordinary games, at the handoffs with 90 to 18 rows left.
good = [s for s in G if G[s][0] <= 172 and was[s] == G[s][0]]; X = np.array([at(s) for s in good])[:, 1:10, 1]; Y = O[:, 1:10, 1]; print('\nshare of the handoffs of the <= 172 games on the boards that are the best q of the ordinary ones, and games that stay there at all nine')
for q in (.1, .25, .5, .75): c = np.quantile(Y, q, axis=0); print(f'  best {q:.0%}: {(X <= c).mean():.0%} of the handoffs (ordinary {(Y <= c).mean():.0%}); all nine: {(X <= c).all(1).mean():.1%} (ordinary {(Y <= c).all(1).mean():.1%})')
# Does a good board at one handoff lead to a good one at the next? Correlation of the price over handoffs 9, 18 and 27 rows apart, ordinary games.
Y = O[:, 1:10, 1] - O[:, 1:10, 1].mean(0); print('\nprice of the board, correlation between handoffs of ordinary games, 95% by whole games')
for lag in (1, 2, 3):
    f = lambda Z: (Z[:, lag:] * Z[:, :-lag]).mean() / (Z ** 2).mean(); V = [f(Y[rng.integers(0, len(Y), len(Y))]) for _ in range(4000)]; print(f'  {9 * lag} rows apart: {f(Y):+.3f} [{np.percentile(V, 2.5):+.3f}, {np.percentile(V, 97.5):+.3f}]')

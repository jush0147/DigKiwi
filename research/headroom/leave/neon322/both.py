"""both.py NEON     Neon's leaving rule (#322) and ours on the same games, at the console's pace, against the present Bound. NEON: a checkout of 9248e9c4.
Games: Neon's 32 of at most 170 pieces and 64 blind ones, traced again with our estimate (good.csv.gz, blind.csv.gz: seed, pieces, lock, rows left, cost). Target 170.
A try takes max(10 s, 2 s + locks / 4): the console starts a game at most every ten seconds unless told otherwise. Bound at 170 is read between Neon's 165 and 172.
Written after both studies had been read. "Not before lock 32" is our change to Neon's rule, since leaving earlier gains no time."""
import gzip, json, os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); N = os.path.join(sys.argv[1], 'research/optimal_stopping'); sys.path[:0] = [N, os.path.dirname(H)]
import rule
from eval_blind import load_data_gz, make_predictors
dp = json.load(open(N + '/frozen_dp_64.json')); told = make_predictors(dp['calibration'])[1]; D = N + '/data/'; T = 170
load = lambda *n: list(load_data_gz([f'{D}{x}_sum.csv' for x in n], [f'{D}{x}_trace.csv.gz' for x in n]).values()); good, blind = load('godruns_le170'), load('blind_b1', 'blind_b2')
G = {}
for f in ('good', 'blind'):
    for l in gzip.open(f'{H}/{f}.csv.gz', 'rt'): s, n, i, r, c = l.strip().split(','); G.setdefault(int(s), (int(n), []))[1].append((int(r), float(c)))
print(f'{len(good)} good and {len(blind)} blind games; the same count in both programs: {sum(G[g["seed"]][0] == g["locks"] for g in good + blind)}')
rule.H = .1; rule.x = np.arange(700) * .1 + 145; rule.S0, rule.S1 = .655 ** .5, .2073 ** .5
R1 = json.load(open(H + '/../rule.json')); R2 = {'fit': [-8.126, 1.8588, 1.286], 'leave_above': {str(T): rule.solve(T)[2]}}
def bound(g, t): k = sorted(g['det']); return min(np.interp(t, k, [g['det'][x] or 999 for x in k]), g['locks'], t)
def neon(g, most, wait):
    """Neon's reading: at the first lock of every row, and with a wait also at the lock where it ends."""
    last = -1
    for l, d, w in g['trace']:
        if d < 100 and l >= wait and (d != last or wait) and l + told(d, w) > most[d]: return l
        last = d
    return 999
def ours(g, J): (a, b, c), most = J['fit'], J['leave_above'][str(T)]; return next((i for i, (r, q) in enumerate(G[g['seed']][1][:T]) if i + a + b * r + c * q > most[i]), 999)
secs = lambda q: np.maximum(10, 2 + np.asarray(q) / 4); rng = np.random.default_rng(1); I, K = rng.integers(0, 64, (10000, 64)), rng.integers(0, 32, (10000, 32)); X = {}; b = np.array([bound(g, T) for g in blind]); span = lambda x: '[%.2f, %.2f]' % tuple(np.percentile(x, [2.5, 97.5]))
def show(name, f):
    q = np.minimum([f(g) for g in blind], b); k = np.array([f(g) >= g['locks'] for g in good]); X[name] = k[K].mean(1) * secs(b)[I].mean(1) / secs(q)[I].mean(1)
    print(f'{name:32s} keeps {k.sum()} of 32, a try {secs(b).mean():.1f} -> {secs(q).mean():.1f} s, hits an hour x{k.mean() * secs(b).mean() / secs(q).mean():.2f} {span(X[name])}; blind games left before ten seconds: {np.mean(q < 32):.0%}')
for wait, name in ((0, 'Neon, as frozen'), (32, 'Neon, not before lock 32')):
    for c0 in (8, 12, 20): show(f'{name}, c0 {c0}', lambda g: neon(g, dp['dp'][str(T)][str(c0)]['cost']['thresholds'], wait))
show('Opus, registered', lambda g: ours(g, R1)); show('Opus, recalibrated', lambda g: ours(g, R2))
for a in ('Neon, as frozen, c0 8', 'Neon, not before lock 32, c0 12'): x = X[a] / X['Opus, recalibrated']; print(f'{a} / Opus, recalibrated: x{np.median(x):.2f} {span(x)}')
for at in (32, 60, 90, 120):
    a, c = [], []
    for g in blind: l, d, w = g['trace'][at]; r, q = G[g['seed']][1][at]; a.append(l + told(d, w) - g['locks']); c.append(l + R2['fit'][0] + R2['fit'][1] * r + R2['fit'][2] * q - g['locks'])
    print(f'expected minus real count at lock {at}: Neon {np.mean(a):+.2f} sd {np.std(a):.2f}, Opus {np.mean(c):+.2f} sd {np.std(c):.2f}, together {np.corrcoef(a, c)[0, 1]:.2f}')
f = secs([g['locks'] for g in blind]).mean(); print(f'whole games: {f:.1f} s a try, so leaving alone gives at most x{f / 10:.2f}')
for t in (156, 161, 165, 170): v = secs([bound(g, t) for g in blind]).mean(); print(f'Bound {t}: {v:.1f} s a try, so leaving alone gives at most x{v / 10:.2f} over it')

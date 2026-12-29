"""grade.py GAMES RESULTS TRACES..     The registered reading of part D in ../README.md. GAMES: lines of run.sh. RESULTS and TRACES as for ../grade.py. The same games, the rule with our own estimate against the rule with the player's."""
import csv, glob, gzip, json, os, sys, numpy as np
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); J = json.load(open(H + '/console_rule.json')); A, B, C = J['fit']; most = np.array(J['leave_above']['172']); T = 172
new = {l.split(',')[0]: (l.split(',')[2], int(l.split(',')[3])) for l in open(sys.argv[1])}; G = {}
for f in sys.argv[3:]:
    for l in open(f): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(r), float(c)))
listed = {n: [l.strip().split(',') for l in open(f'{H}/{n}.txt')] for n in ('good', 'some')}
proof = {v[0]: [int(x) or 999 for x in v[3].split()] for f in glob.glob(sys.argv[2] + '/giveup-*/games.csv') for v in (l.split(',') for l in open(f))}; AT = [159, 161, 167, 170, 172, 175]
def old(s): n, x = G[s]; g = np.array([i + A + B * r + C * c for i, (r, c) in enumerate(x)])[:T]; o = np.flatnonzero(g > most[:len(g)]); return int(o[0]) if len(o) else 999
good = [s for s, n in listed['good'] if s in new and int(n) <= T and G[s][0] == int(n)]; some = [s for s, n in listed['some'][:200] if s in new]; end = {s: int(n) for s, n in listed['some']}
bound = np.array([min(np.interp(T, AT, proof[s]), end[s], T) for s in some]); secs = lambda q: np.maximum(10, 2 + np.minimum(q, bound) / 4)
kept = {'ours': np.array([old(s) >= G[s][0] for s in good]), "the player's": np.array([new[s] == ('finish', G[s][0]) for s in good])}; stop = {'ours': np.array([old(s) for s in some]), "the player's": np.array([new[s][1] if new[s][0] == 'leave' else 999 for s in some])}
print(f'{len(good)} games of at most {T}, {len(some)} ordinary ones; the good games end as', {x: [new[s][0] for s in good].count(x) for x in {new[s][0] for s in good}})
r = np.random.default_rng(1); K, I = r.integers(0, len(good), (10000, len(good))), r.integers(0, len(some), (10000, len(some))); X = {}; span = lambda x: '[%.3f, %.3f]' % tuple(np.percentile(x, [2.5, 97.5])); b = secs(np.full(len(some), 999))
for n in kept: q = secs(stop[n]); X[n] = kept[n][K].mean(1) * b[I].mean(1) / q[I].mean(1); print(f'{n}: keeps {kept[n].sum()} of {len(good)}, a try {b.mean():.1f} -> {q.mean():.1f} s; hits an hour x{kept[n].mean() * b.mean() / q.mean():.2f} {span(X[n])} over Bound')
x = X["the player's"] / X['ours']; print(f"MAIN D: the player's / ours x{np.median(x):.3f} {span(x)}   {'pass' if np.percentile(x, 2.5) > .9 else 'no'}")

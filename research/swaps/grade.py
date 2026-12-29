"""grade.py PRICED GAMES ENVELOPES     What the replaced lock of #352 is worth in every changed game: rows dug minus the cost of the board, the new lock against V2 Wide's own. PRICED: boards.mjs priced by `tastes NET 64 price`
(luck off in the fourth column, one number a future). GAMES, ENVELOPES: results/games.csv and results/envelopes.json of #352. 95% by games."""
import sys, csv, json, numpy as np
W = {}
for l in open(sys.argv[1]):
    v = l.rstrip('\n').split('\t')
    if v[3]: W.setdefault(int(v[0]), {})[v[1]] = int(v[2]), np.array([float(x) for x in v[3].split(',')]) / 1000
games = {int(g['i']): g for g in csv.DictReader(open(sys.argv[2]))}; proof = {x['i']: x['verdict'] for x in json.load(open(sys.argv[3]))}
ids = sorted(i for i in W if len(W[i]) == 2); d = {i: W[i]['swap'][0] - W[i]['wide'][0] - (W[i]['swap'][1] - W[i]['wide'][1]) for i in ids}
m = np.array([d[i].mean() for i in ids]); se = np.array([d[i].std(ddof=1) / len(d[i]) ** .5 for i in ids]); dug = np.array([W[i]['swap'][0] - W[i]['wide'][0] for i in ids]); saved = np.array([int(games[i]['finish_saved']) for i in ids])
rng = np.random.default_rng(1)
def say(x): r = rng.integers(0, len(x), (10000, len(x))); return '%+.3f [%+.3f, %+.3f]' % (x.mean(), *np.percentile(x[r].mean(1), [2.5, 97.5]))
print(len(ids), 'games of', sum(g['changed'] == '1' for g in games.values()), 'with both boards priced; noise of one game', f'{np.sqrt((se ** 2).mean()):.3f} rows')
print('the new lock against V2 Wide  ', say(m), 'rows; a start, unchanged ones as zero', say(np.r_[m, np.zeros(64 - len(m))]))
print('  rows dug at once            ', say(dug.astype(float))); print('  the board it leaves         ', say(m - dug))
print('whole games, pieces saved     ', say(saved.astype(float)), '; in rows at 1.83 pieces a row', say(saved / 1.83)); print('  whole games minus the price ', say(saved / 1.83 - m), 'rows')
for k in ('sub', 'unresolved', 'wide', 'equal'):
    q = np.array([proof[i] == k for i in ids]); print(f'  proof {k:10s} {q.sum():2d} games', say(m[q]) if q.sum() > 1 else m[q])
for k in (0, 1): q = dug == k; print(f'  digs {k} more          {q.sum():2d} games', say(m[q]) if q.sum() > 1 else m[q])
print('better by more than two errors', (m > 2 * se).sum(), ', worse', (m < -2 * se).sum(), '; best', np.sort(m)[::-1][:4].round(2), 'worst', np.sort(m)[:4].round(2)); print('correlation of price and whole game', round(np.corrcoef(m, saved)[0, 1], 2))

"""fit.py   From fit.csv to deploy/give-up.json, with the frozen method of #95 (rule.py, unchanged). Two seconds to start, 4 locks a second, at least 10 seconds per entry."""
import json, math
import rule
rule.SETUP = 2.
games = []
for l in open('fit.csv'):
    seed, dug, locks, proof, trail = l.strip().split(','); assert dug == '100'
    games.append(dict(locks=int(locks), trail=[[int(x)] for x in trail.split()][:rule.LAST // rule.STEP]))
m = rule.model(games, 0); print(len(games), 'games', {k: v if isinstance(v, (int, list)) else round(v, 4) for k, v in m.items()})
for rule.SETUP in (1.5, 3.):
    print('start', rule.SETUP, 's, target 172:', *[max(0, math.ceil(v - 1e-9)) for k, v in sorted(rule.solve(m, 172, 'main')[1].items()) if k >= 28])
rule.SETUP = 2.
rows = {}
for target in range(156, 181):
    rate, cut = rule.solve(m, target, 'main')
    # Leaving before lock 28 saves no time.
    rows[target] = [max(0, math.ceil(cut[k] - 1e-9)) for k in range(28, rule.LAST + 1, rule.STEP)]
    print(target, f'{rate * 3.6e6:.3g} hits per 1000 h', *rows[target])
json.dump(dict(strategy='wide_v2_48_net', first=28, every=7, rows=rows), open('../../deploy/give-up.json', 'w'))

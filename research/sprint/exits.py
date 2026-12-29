"""exits.py PRICED     What other last two locks win back, from exits.mjs priced by `tastes .. price` (luck off in the seventh column, one number a future). Total = rows dug minus the cost of the board, against V2 Wide 48 Net
over the same number of locks. The cheapest board is picked with half of the futures and priced with the other half, both ways round. 95% by worlds."""
import sys, numpy as np
W = {}
for l in open(sys.argv[1]):
    v = l.rstrip('\n').split('\t')
    if not v[5]: continue
    W.setdefault(v[0], {})[v[1]] = (int(v[2]), int(v[4]), np.array([float(x) for x in v[5].split(',')]) / 1000, int(v[3]))
all_ = len(W); W = {w: x for w, x in W.items() if 'kept' in x and 'wide' in x}; print(len(W), 'worlds of', all_, 'with both players priced;', sum(len(x) - 1 for x in W.values()), 'boards for the strategy,', sum(len(x) > 2 for x in W.values()), 'worlds with a choice')
R = {k: [] for k in ('kept', 'next hole', 'cheapest', 'dearest')}; swap = 0
for x in W.values():
    own = [k for k in x if k != 'wide']; wd, _, wc, _ = x['wide']; h = np.arange(len(wc)) % 2 == 0; tot = lambda k, q: x[k][0] - x[k][2][q].mean() - wd + wc[q].mean(); al = np.ones(len(wc), bool)
    R['kept'].append(tot('kept', al)); most = max(own, key=lambda k: bin(x[k][1]).count('1')); R['next hole'].append(tot(most, al))
    for name, f in (('cheapest', min), ('dearest', max)): p = [f(own, key=lambda k: x[k][2][q].mean()) for q in (h, ~h)]; R[name].append((tot(p[0], ~h) + tot(p[1], h)) / 2); swap += name == 'cheapest' and sum(k != 'kept' for k in p) / 2
r = np.random.default_rng(1).integers(0, len(W), (10000, len(W))); say = lambda d: '%+.3f [%+.3f, %+.3f]' % (d.mean(), *np.percentile(d[r].mean(1), [2.5, 97.5]))
R = {k: np.array(v) for k, v in R.items()}
for k, v in R.items(): print(f'{k:10s} total against V2 Wide {say(v)} rows; against kept {say(v - R["kept"])}')
print(f'the cheapest is another board than the strategy\'s own in {swap / len(W):.0%} of the worlds; rows dug {np.mean([x["kept"][0] for x in W.values()]):.2f} against {np.mean([x["wide"][0] for x in W.values()]):.2f}')

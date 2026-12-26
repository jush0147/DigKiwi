"""Descriptive paired checks of the public tables in Opus #165. No simulator."""
import csv
from collections import defaultdict
from fractions import Fraction
from statistics import mean, stdev
from random import Random
from pathlib import Path

folder = Path(__file__).resolve().parent.parent / 'target/opus'
candidates = {v[0]: int(v[2]) for v in (line.split() for line in open(folder/'cases.log'))}
runs = defaultdict(dict)
for key, tag, *data in csv.reader(open(folder/'settle.csv')):
    assert key in candidates and tag not in runs[key]
    runs[key][tag] = [Fraction(x) for x in data]
assert candidates.keys() - runs.keys() == {'blind-22-80'}
assert len(candidates) == 26 and len(runs) == 25

pairs = {}
clusters = defaultdict(list)
for key, rows in runs.items():
    prior = rows.pop('word')
    assert set(rows) == set(map(str, range(64)))
    assert all(len(r) == len(prior) for r in rows.values())
    j = prior.index(min(prior[1:]), 1)
    differences = [(r[j] - r[0]) * Fraction(100, 53) for r in rows.values()]
    m = float(mean(differences))
    pairs[key] = (m, stdev(differences) / 8)
    clusters[key.rsplit('-', 1)[0]].append(m)
    print(key, 'pick', j, 'mean %.6f se %.6f' % pairs[key])

def quantiles(vals):
    s = sorted(vals)
    n = len(s)
    return '%.6f %.6f' % (s[n//40], s[n-n//40])

print('selected, complete, games', len(candidates), len(pairs), len(clusters))
rng = Random(1)
all_rows = [v for v, e in pairs.values()]
for name, scores in [('all', all_rows)] + [
    (label, [v for k, (v, e) in pairs.items() if (candidates[k] >= 20) == flag])
    for label, flag in [('at least 20', True), ('fewer', False)]
]:
    samples = (sum(rng.choices(scores, k=len(scores))) / len(scores) for _ in range(20000))
    print(name, len(scores), '%.6f' % mean(scores), quantiles(samples))

print('above +2SE / below -2SE', sum(v > 2*e for v,e in pairs.values()),
      sum(v < -2*e for v,e in pairs.values()))
print('largest means', sorted(pairs, key=lambda k: -pairs[k][0])[:2])
print('mean without two largest %.6f' % mean(sorted(all_rows)[:-2]))
print('omitted value needed for zero mean %.6f' % -sum(all_rows))

games = list(clusters.values())
loo = [mean(t for j,g in enumerate(games) if i != j for t in g) for i in range(len(games))]
print('omit one game, position weights %.6f %.6f' % (min(loo),max(loo)))
print('positive game means',sum(mean(g)>0 for g in games))
print('equal game weights %.6f' % mean(map(mean,games)))
rng = Random(165)
totals = [(sum(g), len(g), mean(g)) for g in games]
pos, equal = [], []
for _ in range(50000):
    sums, sizes, means = zip(*rng.choices(totals, k=len(games)))
    pos.append(sum(sums)/sum(sizes))
    equal.append(sum(means)/len(games))
print('cluster bootstrap, position weights',quantiles(pos))
print('cluster bootstrap, equal game weights',quantiles(equal))

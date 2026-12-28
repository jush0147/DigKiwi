"""Exploratory tie-breaking rules, all followed by optimal legal replanning."""
import gzip
import json
import sys
from fractions import Fraction
from collections import Counter, defaultdict
from value import out, graphs

groups = defaultdict(Counter)
for ref, n, m, arms in map(json.loads, gzip.open(out/'values.jsonl.gz')):
    i, parent, u, z = ref
    if z is not None:
        continue
    g = graphs[i]
    best = max(a[0].bit_count() for a in arms.values())
    scores = []
    for k, a in arms.items():
        if a[0].bit_count() != best:
            continue
        child = g['raw'][4][parent][g['labels'][4][parent].index(k)]
        h, _, d = map(int, g['physical'][5][child].split('/')[:3])
        scores.append((Fraction(a[1], 9*n*m), h > 9-d, k.endswith('/-1')))
    uniform = sum(x for x, _, _ in scores)/len(scores)
    for name in ['all', 'without_135' if i != 48 else 'only_135',
                 'only_13' if i == 13 else 'without_13']:
        group = groups[name]
        group["n"] += 1
        group["uniform"] += uniform
        group["best_short"] += max(x for x, _, _ in scores)
        group["best_long"] += Fraction(max(a[1] for a in arms.values()), 9*n*m)
        for j, policy in enumerate(['refill', 'dig'], 1):
            subset = [s[0] for s in scores if s[j]]
            v = sum(subset)/len(subset) if subset else uniform
            group[policy] += v
            group[policy+'_wins'] += v > uniform
            group[policy+'_losses'] += v < uniform
for name, v in groups.items():
    for k in ['uniform','best_short','best_long','refill','dig']:
        v[k] = round(float(v[k]*100/v['n']), 6)
print(dict(groups))
raw = json.dumps(groups, indent=2)+'\n'
p = out / 'ties.json'
if '--save' in sys.argv:
    with p.open('x') as f:
        f.write(raw)
else:
    assert p.read_text() == raw

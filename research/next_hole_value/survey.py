"""Report conditional counts, keeping hidden and known hole populations separate."""
import json
import sys
import gzip
from collections import Counter, defaultdict
from fractions import Fraction
from random import Random
from value import out, describe, save

seven = {tuple(r): v for r, v in map(json.loads, gzip.open(out / 'seven.jsonl.gz'))}
groups = defaultdict(Counter)
by_input = defaultdict(Counter)
chosen, controls = [], defaultdict(list)
rng = Random(30110)
sums = defaultdict(lambda: defaultdict(Fraction))
joint = Counter()


def changes(a, b):
    return max(y for x, y in zip(a, b) if x == max(a)) < max(b)


for ref, n, m, menu in map(json.loads, gzip.open(out / "values.jsonl.gz")):
    i, p, u, z = ref
    hidden = z is None
    label = "hidden" if hidden else "visible"
    denominator = n*m*(9 if hidden else 1)
    short, actual, late, early, next_y, oracle = map(list, zip(*menu.values()))
    counts = [a.bit_count() for a in short]
    s, v = max(counts), max(actual)
    old = [x for c, x in zip(counts, actual) if c == s]
    vals = dict(short=s*m*(9 if hidden else 1), best=v, best_old=max(old), worst_old=min(old),
                early=max(early), next_y=max(next_y), oracle=max(oracle))
    flags = dict(all=True, several=len(menu) > 1, live=v > 0, forced=max(old) < v,
                 tie_spread=max(old) != min(old), ruined=max(old) == 0 < v,
                 early=v < max(early), next_y=v < max(next_y), oracle=v < max(oracle),
                 strict=any((a & b) == a and a != b and x > y for a, x in zip(short, actual)
                            for b, y in zip(short, actual)) if v and min(counts) < s else False)
    if hidden:
        mid = seven[tuple(ref)]
        assert all(a <= b <= c for a, b, c in zip(late, mid, actual))
        flags.update(before7=max(mid) < v, from7=max(late) < max(mid), delay=max(late) < v,
                     change7=changes(mid, actual), change9=changes(late, actual),
                     early_changes=changes(early, actual), interaction=max(oracle)>max(early)+max(next_y)-v,
                     complement=max(oracle) > v == max(early) == max(next_y))
        vals.update(delay=max(late), seven=max(mid))
        joint[flags['forced'], flags['change7']] += 1
    for k, x in vals.items():
        sums[label][k] += Fraction(x, denominator)
    active = [k for k, a in flags.items() if a]
    for key in (label, label+'_ex135' if i != 48 else label+'_135'):
        groups[key].update(active)
    by_input[label, i].update(active)
    if flags['forced'] or flags['next_y'] or flags.get('change7') or flags.get('interaction'):
        chosen.append((ref, active, menu))
    else:
        controls[label, v > 0].append((ref, active, menu))

for pool in controls.values():
    chosen.extend(rng.sample(pool, 8))
audit = []
for ref, active, menu in chosen:
    i, p, u, z = ref
    audit.append(dict(ref=ref, obs=describe(i, p, u), flags=active, menu=menu, seven=seven.get(tuple(ref))))
save('queries.jsonl.gz', audit)
result = dict(groups=dict(groups), by_input=[[a, i, c] for (a, i), c in sorted(by_input.items())],
              means={label: {k: str(v/groups[label]['all']) for k, v in vals.items()} for label, vals in sums.items()},
              joint=[[int(a), int(b), c] for (a,b), c in joint.items()])
raw = json.dumps(result, indent=2)+'\n'
target = out / 'summary.json'
if '--save' in sys.argv:
    with target.open('x') as f:
        f.write(raw)
else:
    assert target.read_text() == raw
print(dict(groups))
print('Audit jobs', len(audit), 'joint', joint)
for k, vals in result['means'].items():
    print(k, {n: round(float(Fraction(v))*100, 4) for n, v in vals.items()})

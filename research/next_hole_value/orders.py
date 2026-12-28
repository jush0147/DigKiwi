"""Score a fixed move order across all 7! suffixes and price early hole signals."""
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from itertools import combinations, permutations

base = Path(__file__).resolve().parent / 'evidence'
rows = [*map(json.loads, gzip.open(base / "all-orders.jsonl.gz"))]
assert [r[0] for r in rows] == [''.join(p) for p in permutations("IOTSZJL", 6)]
forbid = {}
tally = Counter()
sums = Counter()
prefixes = defaultdict(Counter)
byhole = Counter()
three = []
fixed = ["019", "3", "4", "5", "6", "7", "8"]


def covered(sets, target):
    return any(set(target) <= set(s) for s in sets)


for word, same, early, late in rows:
    assert same and early[:3] == late[:3]
    old, extra, union, options = late
    assert '9' not in union
    assert early[3] in ([], [union])
    full, best = len(union), max(map(len, options), default=0)
    assert full >= best
    sums.update(dict(old_paths=old, extra_paths=extra, old_words=bool(old), extra_words=bool(extra),
                     early=full, late=best, strict=full>best))
    byhole.update(union)
    prefixes[word[:4]].update(dict(early=full, late=best))
    if not union:
        continue
    for code in fixed:
        assert covered(options, set(union) & set(code))
    for a, b in combinations(union, 2):
        if not covered(options, a+b):
            forbid.setdefault(a+b, word)
    for n in range(1, 4):
        witness = next((c for c in combinations(options, n) if set(''.join(c)) == set(union)), None)
        if witness:
            tally[n] += 1
            if n == 3:
                three.append([word, union, witness])
            break
    else:
        raise AssertionError(word)
assert len(prefixes) == 840
assert all(a+b in forbid for a, b in combinations("0345678", 2))
sums["strict_prefixes"] = sum(v["early"] > v["late"] for v in prefixes.values())
observed = dict(sums=sums, byhole=byhole, minimal=tally, three=three,
                conflicts=forbid, fixed=fixed, prefixes=dict(prefixes))
data = json.dumps(observed, indent=2)+'\n'
p = base / 'orders.json'
if '--save' in sys.argv:
    with p.open('x') as f:
        f.write(data)
else:
    assert p.read_text() == data
print(sums, tally, byhole, len(forbid))

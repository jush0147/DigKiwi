"""again.py RESULTS     Do boards come back? Only the cells above the garbage are looked at; not the holes, pieces or Hold. Boards of V2 Wide's own walks (the plain ones of `tastes`), and all of the nine kinds of walk."""
import collections, glob, gzip, sys, numpy as np
S = collections.defaultdict(list)
for f in glob.glob(sys.argv[1] + '/tastes-*/tastes.tsv.gz'):
    for l in gzip.open(f, 'rt'):
        if l.endswith('\n'): v = l.split('\t'); S[v[0]].append((int(v[8]), v[10]))
flip = lambda c: sum(((c >> (10 * r + x)) & 1) << (10 * r + 9 - x) for r in range(6) for x in range(10))
for name, b in (('V2 Wide', S['plain']), ('all nine walks', [x for v in S.values() for x in v])):
    for how, key in (('as they are', [c for c, _ in b]), ('mirror images as one', [min(c, flip(c)) for c, _ in b]), ('with the first hole', [(c, h[:1]) for c, h in b])):
        n = collections.Counter(key); one = sum(v == 1 for v in n.values()); top = sorted(n.values(), reverse=True); print(f'{name}, {how}: {len(b)} boards, {len(n)} different, seen once {one / len(b):.1%} (= chance that the next is new), most common {top[:5]}, empty {n.get(0, 0)}')

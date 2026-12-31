"""ask.py WALK COST OUT     The positions of a walk once each, with every different move, for grade.cpp. COST: best6.csv, so that the quick starts come first."""
import sys
sec = {l.split(',')[0]: float(l.split(',')[6]) for l in open(sys.argv[2])}; P = {}
for l in open(sys.argv[1]):
    a = l.split(); s = P.setdefault(tuple(a[1:9]), {})   # base, holes, pieces, locks, dug, hand, held, rows
    for m in a[9:]: s[m] = 1
with open(sys.argv[3], 'w') as f:
    for n, (k, s) in enumerate(sorted(P.items(), key=lambda x: (sec.get(x[0][0], 1e9), x[0][0]))): f.write(' '.join([str(n), *k, *s]) + '\n')

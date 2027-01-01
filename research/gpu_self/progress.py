"""progress.py LOG..     How a run got better: one line for every 50 million locks. Longest: pieces it beats in 3 games of 10 for its longest games, rarest: in 1 of 217. For learn.py: pieces per 100 rows while learning."""
import re, sys
for f in sys.argv[1:]:
    print(f.split('/')[-1]); last = 0
    for l in open(f):
        m = re.match(r'([0-9.]+)M locks, ([0-9]+) s', l)
        if not m or float(m[1]) < last + 50: continue
        last = float(m[1]) // 50 * 50; g = lambda p: (re.search(p, l) or [None, '-'])[1]
        print(f"{float(m[1]):7.0f}M  {int(m[2]) / 3600:5.2f} h  up to {g('up to ([0-9]+)'):>3}  longest {g('for the longest ([0-9.]+)'):>6}  rarest {g('the rarest ([0-9.]+)'):>6}  per 100 rows {g('per 100 rows ([0-9.]+)'):>6}")

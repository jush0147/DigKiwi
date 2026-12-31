"""boards.py BOARDS PRICES..     The input of `second_level`: BOARDS is headroom-boards.tsv.gz of #212, PRICES its headroom.csv files. Adds the place of the lock with the lowest mean cost in the 48 futures of #212 (only locks priced in all of them)."""
import sys, gzip
P = {}
for f in sys.argv[2:]:
    for l in open(f):
        h, *locks = l.strip().split(';'); s, t = h.split(',')[:2]; P[s, t] = [[float(v) for v in x.split(',')] for x in locks]
n = w = 0
for l in gzip.open(sys.argv[1], 'rt'):
    s, t, locks, see = l.rstrip('\n').split('\t'); p = P[s, t]; words = [float(x.split(',')[3]) for x in locks.split(';')]
    assert len(p) == len(words) and all(abs(a[0] - b) < .0011 for a, b in zip(p, words)), (s, t)
    m = [sum(x[1:]) / len(x[1:]) if len(x) == len(p[0]) else 1e9 for x in p]; b = min(range(len(m)), key=lambda i: m[i]); n += 1; w += b > 0
    print(s, t, locks, b, see, sep='\t')
print(n, 'boards,', w, 'with a better lock than V2 Wide\'s own in the futures of #212', file=sys.stderr)

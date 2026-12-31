"""all.py BOARDS PRICES..     boards.tsv.gz with a sixth column: the places of the locks that #212 did not give up after twelve futures (PRICES: its headroom.csv files)."""
import sys, gzip
P = {}
for f in sys.argv[2:]:
    for l in open(f):
        h, *k = l.strip().split(';'); s, t = h.split(',')[:2]; P[s, t] = [x.count(',') for x in k]
for l in gzip.open(sys.argv[1], 'rt'):
    l = l.rstrip('\n'); s, t, locks, *_ = l.split('\t'); n = P[s, t]; assert len(n) == len(locks.split(';')) and n[0] == 48
    print(l, ','.join(str(i) for i, x in enumerate(n) if x == 48), sep='\t')

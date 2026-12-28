"""split.py WORDS BOARDS.json BOARDS.tsv > DISAGREED.tsv     The boards on which the lock the player likes best scores lower in #277's count than another of the tied locks: that lock first, then the best-scoring one."""
import sys, json, numpy as np
meta = json.load(open(sys.argv[2])); B = {tuple(l.split('\t')[:2]): l.rstrip('\n').split('\t') for l in open(sys.argv[3])}
for l in open(sys.argv[1]):
    k, h, *v = l.rstrip('\n').split('\t')
    if k == 'b29': continue
    c = [np.mean([int(y) for y in x.split(',')]) for x in v]; s = [x[int(h)] for x in meta[k]]; i, j = int(np.argmin(c)), max(range(len(s)), key=lambda i: (s[i], -c[i]))
    if s[i] < s[j]:
        t = B[k, h][2].split(';'); print(k, h, t[i] + ';' + t[j], B[k, h][3], sep='\t'); print(k, h, s[i], s[j], f'{(c[j] - c[i]) / 1000:.3f}', file=sys.stderr)

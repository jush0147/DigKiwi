#!/usr/bin/env python3
"""Pieces per cleared row, paired by seed, against the judge told Hold and the next four holes. ten.py [ten.csv]"""
import csv, sys, numpy as np
D = {}
odd = {}
for d, told, seed, status, p, c in csv.reader(open(sys.argv[1] if len(sys.argv) > 1 else 'results/ten.csv')):
    D[int(d), told, int(seed)] = (float(p), float(c)); odd[status] = odd.get(status, 0) + 1
print('endings', odd)
rng = np.random.default_rng(1)
def ratio(a, b, i): return (a[i, 0].sum() / a[i, 1].sum()) / (b[i, 0].sum() / b[i, 1].sum())
print('depth,told,games,pieces/row,extra % over h4 (95% interval)')
for d in (6, 5, 4, 3):
    seeds = [s for s in range(2001, 2101) if all((d, t, s) in D for t in ('h4', 'h1', 'h0', '-4', '-0'))]
    if len(seeds) < 10: continue
    A = {t: np.array([D[d, t, s] for s in seeds]) for t in ('h4', 'h1', 'h0', '-4', '-0')}
    for t, a in A.items():
        n = len(seeds); x = [ratio(a, A['h4'], rng.integers(0, n, n)) for _ in range(4000)]
        print(f"{d},{t},{n},{a[:,0].sum()/a[:,1].sum():.4f},{100*(ratio(a, A['h4'], np.arange(n))-1):+.2f} ({100*(np.percentile(x,2.5)-1):+.2f} to {100*(np.percentile(x,97.5)-1):+.2f})")

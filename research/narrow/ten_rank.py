#!/usr/bin/env python3
"""Pieces per cleared row when a board is known by R numbers, paired by seed; share of the gap from R=1 to the full judge."""
import csv, numpy as np
D = {}
for d, a, s, _, p, c in csv.reader(open('results/ten_rank.csv')): D[a, int(s)] = (float(p), float(c))
for d, a, s, _, p, c in csv.reader(open('results/ten.csv')):
    if d == '6': D[a, int(s)] = (float(p), float(c))
rng = np.random.default_rng(1)
def table(arms, base):
    S = [s for s in range(2001, 2101) if all((a, s) in D for a in arms)]
    if len(S) < 5: return
    X = {a: np.array([D[a, s] for s in S]) for a in arms}; I = rng.integers(0, len(S), (4000, len(S)))
    q = lambda a, i: X[a][i, 0].sum(-1) / X[a][i, 1].sum(-1); al = np.arange(len(S)); w = arms[1]
    ci = lambda x: f'({np.percentile(x, 2.5):.2f} to {np.percentile(x, 97.5):.2f})'
    print(f'{len(S)} games')
    for a in arms:
        e = lambda i: 100 * (q(a, i) / q(base, i) - 1); g = lambda i: 100 * (q(w, i) - q(a, i)) / (q(w, i) - q(base, i))
        print(f'{a:5} {q(a, al):.4f} pieces/row, extra {e(al):+.2f}% {ci(e(I))}, gap closed {g(al):.0f}% {ci(g(I))}')
table(['all', 'r1', 'r3', 'r6', 'r11', 'r21', 'r41'], 'all')
table(['h4', '-0', 'h1', 'h1x4', 'h0', 'h0x4', '-4', '-4x4'], 'h4')

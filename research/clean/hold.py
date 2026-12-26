"""Own check of #173: play every order of the bag with every use of Hold, collect the words it can supply, and count the orders per word."""
from itertools import permutations, product
from math import factorial as f
from collections import Counter
bad = tot = 0
for n in range(1, 8):
    S = 'abcdefg'[:n]
    for H in (S[0], 'x'):                       # Hold is one of the remaining kinds, or none of them
        C = Counter()
        for p in permutations(S):
            level = {('', H)}
            for c in p:                         # c arrives: lock it, or lock the held one and keep c
                level = {(w + c, h) for w, h in level} | {(w + h, c) for w, h in level}
                for w in {w for w, _ in level}: C[w] += 1
        for k in range(1, n + 1):
            for w in product(sorted(set(S + H)), repeat=k):
                w = ''.join(w); m = Counter(w); have = Counter(S + H)
                say = 0 if m - have else (f(n - k) if H not in w else 2 ** (k - w.index(H) - 1) * f(n - k + 1))
                tot += 1; bad += say != C[w]
                if w in ('itjlz',): print(w, C[w])
        print(n, H, 'checked so far', tot, 'wrong', bad, flush=True)

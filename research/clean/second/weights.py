"""Can each closed set of schedules of #193 be told by weights: a schedule is possible exactly when the weights of its digging locks add up to at most T?  Six locks for comparison."""
import json, sys, itertools
from ideals import ideals
def table(n, top):
    out = {}
    for w in itertools.combinations_with_replacement(range(top, -1, -1), n):          # an early dig never weighs less than a late one
        s = [sum(w[i] for i in range(n) if m >> i & 1) for m in range(1 << n)]
        for T in sorted(set(s)): out.setdefault(sum(1 << m for m in range(1 << n) if s[m] <= T), (w, T))
    return out
if __name__ == '__main__':
    F = {f for f in ideals(5)[2] if f}
    for top in range(1, 10):
        t = table(5, top); print('five locks, weights up to', top, ':', len(F & set(t)), 'of', len(F), '; outside the list', len(set(t) - F))
        if F <= set(t): break
    json.dump({str(f): [list(t[f][0]), t[f][1]] for f in sorted(F)}, open('weights.json', 'w'))
    F = {f for f in ideals(6)[2] if f}; t = table(6, 9); print('six locks, weights up to 9 :', len(F & set(t)), 'of', len(F))

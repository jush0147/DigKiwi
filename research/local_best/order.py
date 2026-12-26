"""What the third lock may know, and how many different first three locks the wins need. order.py masks.txt BAG"""
import sys, itertools
from collections import defaultdict
w = [''.join(x) for x in itertools.permutations(sorted(sys.argv[2]))]  # the order of next_permutation
pre = [l.split()[1:] for l in open(sys.argv[1]) if l[0] == '#']
M = {tuple(x[:3]): int(x[3]) for x in pre}
bits = lambda f: sum(1 << i for i in range(24) if f(w[i]))
pop = lambda x: bin(x).count('1')
one = {a: bits(lambda x: x[0] == a) for a in sys.argv[2]}
sets = {frozenset(p): bits(lambda x: set(x[:2]) == set(p)) for p in itertools.combinations(sys.argv[2], 2)}
two = {p: bits(lambda x: x[:2] == ''.join(p)) for p in itertools.permutations(sys.argv[2], 2)}
def best(c, groups): return sum(max([pop(m & g) for m in c] or [0]) for g in groups)
by1, by2 = defaultdict(list), defaultdict(list)
for k, m in M.items(): by1[k[0]].append((k[1], m)); by2[k[:2]].append(m)
F = max(map(pop, M.values()))
fixed_set = max(best(v, sets.values()) for v in by2.values())
fixed_order = max(best(v, two.values()) for v in by2.values())
free_order = max(sum(max(best(v, [g for p, g in two.items() if p[0] == a]) for k, v in by2.items() if k[0] == u) for a in one) for u in by1)
def free_set(u):  # the second lock may depend on the first reveal, the third on the set of both and on the second lock
    s = [k for k in by2 if k[0] == u]; top = 0
    for pick in itertools.product(s, repeat=len(one)) if len(s) ** len(one) < 3e5 else []:
        t = 0
        for k in set(pick):
            a = {x for x, y in zip(one, pick) if y == k}
            t += best(by2[k], [sum(g for p, g in two.items() if set(p) == set(q) and p[0] in a) for q in sets])
        top = max(top, t)
    return top
print(sys.argv[1], 'fixed', F, '| second fixed, third sees the set', fixed_set, ', the order', fixed_order, '| second sees the first, third the set', max(map(free_set, by1)), ', the order', free_order)
def width(n):  # n different first three locks on the wins, chosen as Next-5 allows
    top = 0
    for c in itertools.combinations([k for k in M], n) if n < 3 else []:
        if len({k[0] for k in c}) > 1: continue
        by = defaultdict(list); [by[k[1]].append(M[k]) for k in c]
        top = max(top, sum(max(sum(max(pop(m & g) for m in v) for p, g in two.items() if p[0] == a) for v in by.values()) for a in one))
    return top
print('  with 1 and 2 different first three locks', width(1), width(2))

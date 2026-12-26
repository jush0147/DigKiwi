"""Own check of #193. A schedule of n locks is the set of locks that dig; S meets T when its running count is never lower. Count the closed sets of schedules."""
import sys
from itertools import combinations
def poset(n):
    c = [tuple(sum(s >> j & 1 for j in range(i + 1)) for i in range(n)) for s in range(1 << n)]
    return c, [sum(1 << t for t in range(1 << n) if all(a >= b for a, b in zip(c[s], c[t]))) for s in range(1 << n)]          # what s covers, itself included
def ideals(n):
    c, down = poset(n); order = sorted(range(1 << n), key=lambda s: sum(c[s])); F = {0}
    for s in order:                                      # add s to every closed set that already holds all it covers
        need = down[s] & ~(1 << s); F |= {f | 1 << s for f in F if f & need == need}
    return c, down, F
for n in range(1, (int(sys.argv[1]) if __name__ == "__main__" else 0) + 1):
    c, down, F = ideals(n); w = max((bin(f).count('1') and sum(1 for s in range(1 << n) if f >> s & 1 and not any(f >> t & 1 and t != s and down[t] >> s & 1 for t in range(1 << n)))) for f in F) if n < 7 else '-'
    print(n, 'locks: closed sets not empty', len(F) - 1, 'most maximal schedules', w, end='')
    if n == 5:
        G = [f for f in F if f]
        # a question with deadlines (i, a), (j, b)..: is there one schedule with at least a digs by lock i and b by lock j
        one = [(i, a) for i in range(n) for a in range(1, i + 2)]
        for k in (1, 2, 3):
            Q = [sum(1 << s for s in range(1 << n) if all(c[s][i] >= a for i, a in q)) for r in range(1, k + 1) for q in combinations(one, r)]
            print(f'; told apart by up to {k} deadlines {len({tuple(bool(f & q) for q in Q) for f in G})}', end='')
        import json
        A = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
        if A: print('; keys in the atlas', len(A), 'with at most', max(len(v['frontier']) for v in A.values()), 'maximal', end='')
    print(flush=True)

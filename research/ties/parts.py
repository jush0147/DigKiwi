"""parts.py FILES     Splits the preparations really taken into shape, order of pieces, real moves and the player's choice, with 95% intervals over whole games."""
import sys, random
R = random.Random(7)
def ci(rows, f, n=2000):   # rows: (game, values); games drawn again
    g = {}
    for r in rows: g.setdefault(r[0], []).append(r)
    k = list(g); S = {a: ([sum(f(r) for r in g[a]), len(g[a])]) for a in k}; v = []
    for _ in range(n):
        d = [S[a] for a in R.choices(k, k=len(k))]; v.append(sum(x[0] for x in d) / sum(x[1] for x in d))
    v.sort(); return sum(f(r) for r in rows) / len(rows), v[int(.025 * n)], v[int(.975 * n)]
for name in sys.argv[1:]:
    L = [list(map(int, l.split())) for l in open(name)]; D = L[0][0]; ok = [(x[1], x[2] - D, x[3] - D, x[4] - D, x[5] - D) for x in L if 0 <= x[4] <= 30]
    s = f'{D} holes, {len(ok)} of {len(L)} boards |'
    for t, f in [('shape', lambda r: r[1]), ('+order', lambda r: r[2] - r[1]), ('+real moves', lambda r: r[3] - r[2]), ('+player', lambda r: r[4] - r[3]), ('all', lambda r: r[4])]: s += ' %s %.2f [%.2f, %.2f]' % ((t,) + ci(ok, f))
    print(s, '| player as fast as possible %.1f%%' % (100 * sum(r[3] == r[4] for r in ok) / len(ok)))

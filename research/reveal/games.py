# games.py FILES..   whole games with the rule less without, from `games.txt` (seed, without, with)
import sys, math
from collections import Counter
rows = {}
for f in sys.argv[1:]:
    n = 0
    for l in open(f):
        v = l.split()
        assert len(v) == 3 and v[0] not in rows, (f, l)
        rows[v[0]] = (int(v[1]), int(v[2]))
        n += 1
    if n != 1200:
        print('short file', f, n)
n = len(rows)
def mean(x):
    m = sum(x) / len(x)
    return m, math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1) / len(x))
a, b = [v[0] for v in rows.values()], [v[1] for v in rows.values()]
d = [y - x for x, y in zip(a, b)]
m, s = mean(d)
print(n, 'pairs in', len(sys.argv) - 1, 'files; without %.3f, with %.3f' % (mean(a)[0], mean(b)[0]))
print('with less without %+.4f [%+.4f, %+.4f], standard error %.4f' % (m, m - 1.96 * s, m + 1.96 * s, s))
print('same count in %.1f%% of the pairs, fewer %.1f%%, more %.1f%%' % tuple(100 * sum(c(x) for x in d) / n for c in (lambda x: x == 0, lambda x: x < 0, lambda x: x > 0)))
for t in (165, 168, 170, 172, 175):
    p, q = sum(x <= t for x in a), sum(x <= t for x in b)
    e = [(y <= t) - (x <= t) for x, y in zip(a, b)]
    m, s = mean(e)
    print(f'at {t} or fewer: {p} -> {q}, change {1e4 * m:+.1f} in 10,000 [{1e4 * (m - 1.96 * s):+.1f}, {1e4 * (m + 1.96 * s):+.1f}]')
i = sorted(rows)
for k in (0, 1):
    m, s = mean([rows[j][1] - rows[j][0] for j in i[k::2]])
    print('half', k + 1, '%+.4f +- %.4f' % (m, s))

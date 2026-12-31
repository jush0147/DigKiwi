# games.py FILES..   whole games of the joined player less V2 Wide 48 Net, from `games.txt` (seed, V2 Wide 48 Net, joined)
import sys, math
rows = {}
for f in sys.argv[1:]:
    for l in open(f):
        v = l.split()
        assert len(v) == 3 and v[0] not in rows, (f, l)
        rows[v[0]] = (int(v[1]), int(v[2]))
n = len(rows)
def mean(x):
    m = sum(x) / len(x)
    return m, math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1) / len(x))
a, b = [v[0] for v in rows.values()], [v[1] for v in rows.values()]
m, s = mean([y - x for x, y in zip(a, b)])
print(n, 'pairs in', len(sys.argv) - 1, 'files; V2 Wide 48 Net %.3f, joined %.3f' % (mean(a)[0], mean(b)[0]))
print('MAIN joined less V2 Wide 48 Net %+.3f [%+.3f, %+.3f], standard error %.3f' % (m, m - 1.96 * s, m + 1.96 * s, s))
for t in (165, 168, 170, 172, 175, 178):
    m, s = mean([(y <= t) - (x <= t) for x, y in zip(a, b)])
    print(f'at {t} or fewer: {sum(x <= t for x in a)} -> {sum(x <= t for x in b)}, {100 * m:+.2f} points [{100 * (m - 1.96 * s):+.2f}, {100 * (m + 1.96 * s):+.2f}]')
i = sorted(rows)
for k in (0, 1):
    m, s = mean([rows[j][1] - rows[j][0] for j in i[k::2]])
    print('half', k + 1, '%+.3f +- %.3f' % (m, s))

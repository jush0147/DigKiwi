"""My scores of every first lock against Astra 1's. recheck.py ASTRA"""
import csv, sys
from agree import B, geometry, PIECES
want = {}
for r in csv.DictReader(open(B + 'reveal_order/results/roots.csv')):
    m = list(map(int, r['move'].split(',')))
    cells = frozenset((y + m[3] + 1, x + m[2]) for y, x in geometry(PIECES[m[0]], m[1]))
    want.setdefault((int(r['game']), int(r['locked'])), {})[PIECES[m[0]], cells] = tuple(int(r[c]) for c in 'FSR')
low = {(int(r['i']), int(r['t'])): r for r in csv.DictReader(open(B + 'reveal_order/results/scores.csv')) if r['model'] == 'lower'}
got, tot, prefixes, pairs, sec = {}, [0] * 4, 0, 0, 0
for l in open('recheck.csv'):
    g, t, F, S, R, C, p, q, s, roots = l.strip().split(',', 9); k = int(g), int(t)
    for i, x in enumerate((F, S, R, C)): tot[i] += int(x)
    prefixes += int(p); pairs += int(q); sec += float(s); d = got.setdefault(k, {})
    for x in filter(None, roots.split(';')):
        a, b, c, *v = x.split(':'); c = int(c, 16)
        d[a, frozenset((int(b) + i // 10, i % 10) for i in range(60) if c >> i & 1)] = tuple(map(int, v))
bad = [(k, {'/'.join([a[0], str(sorted(a[1]))]): (want.get(k, {}).get(a), got[k].get(a)) for a in set(want.get(k, {})) | set(got[k]) if want.get(k, {}).get(a) != got[k].get(a)}) for k in got if want.get(k, {}) != got[k]]
print('positions', len(got), 'solvable', sum(bool(v) for v in got.values()), 'first locks', sum(len(v) for v in got.values()), 'theirs', sum(len(v) for v in want.values()))
print('sums F S R(first) R(before)', tot, ' prefixes', prefixes, 'pairs', pairs, ' cpu s %.0f' % sec)
print('positions that differ', len(bad)); [print(*x) for x in bad[:10]]
ok = sum(1 for d in got.values() if d and max(v[1] for v in d.values()) == max(max(v[1] for v in d.values()), 0) and any(v[0] >= max([w[2] for b, w in d.items() if b != a] or [0]) for a, v in d.items()))
print('solvable positions with a certified first lock', ok)

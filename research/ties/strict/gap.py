"""gap.py     What a player that sees only Hold, Current and Next-5 loses on short games, and to what. Locks for the first D holes on the same draws; 95% by whole starts (100 starts, 4 or 10 draws each).
known: fewest with everything known. best: exact best legal play (six holes, by start). limit: legal player of strict.cpp, an upper bound on the best legal play. net: V2 Wide 48 Net, the player in use. v2: V2 Wide with 12 futures, no net."""
import gzip, os, random, statistics as S
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results/'); op = lambda f: (gzip.open if f.endswith('gz') else open)(R + f, 'rt')
def rows(f, d, c): return {(p[0], d): int(p[c]) for p in (l.split(',') for l in op(f)) if int(p[c]) > 0}
def short(*F): return {(i, int(d)): int(t.split(',')[-1]) for f in F for i, d, t in (l.split() for l in op(f))}
net, v2 = short('v2wide48net6.txt', 'v2wide48net789.txt'), short('v2wide6.txt', 'v2wide789.txt')
known = {**rows('known6.csv', 6, 5), **rows('known8.csv', 8, 5), **rows('known9.csv', 9, 5)}
limit = {**rows('limit6.csv', 6, 2), **rows('limit8.csv.gz', 8, 2), **rows('limit9.csv.gz', 9, 2)}
cut = {**rows('cut7.csv.gz', 7, 2), **rows('cut8.csv.gz', 8, 2)}; e64 = rows('even64_6.csv.gz', 6, 2)
def ci(x, f=1):
    k = {}
    for i, v in x.items(): k.setdefault(i[:6], []).append(v)
    k = list(k.values()); m = lambda z: sum(map(sum, z)) / sum(map(len, z)); random.seed(1); b = sorted(m(random.choices(k, k=len(k))) for _ in range(4000)); return f'{m(k) / f:.3f} [{b[100] / f:.3f}, {b[3899] / f:.3f}]'
def at(a, b, d, I): return ci({i: a[i, d] - b[i, d] for i in I})
for d in (6, 8, 9):
    I = sorted(i for i, e in limit if e == d); assert all((i, d) in x for i in I for x in (known, net, v2))
    print(f'{d} holes, {len(I)} games, {len({i[:6] for i in I})} starts: known {S.mean(known[i, d] for i in I):.3f}, limit {S.mean(limit[i, d] for i in I):.3f}, net {S.mean(net[i, d] for i in I):.3f}, v2 {S.mean(v2[i, d] for i in I):.3f}; top-outs {sum(limit[i, d] > 90 for i in I)}; limit below known {sum(limit[i, d] < known[i, d] for i in I)}')
    print('   net - known', at(net, known, d, I), '| limit - known', at(limit, known, d, I), '| net - limit', at(net, limit, d, I), '| v2 - limit', at(v2, limit, d, I))
B = {l.split(',')[0]: tuple(map(float, l.split(',')[2:4])) for l in op('best6.csv')}; I = [i for i, d in known if d == 6 and i[:6] in B]; price = {s: b - a for s, (a, b) in B.items()}
print(f'six holes, exact, {len(B)} starts: best - known', ci({s + '.': v for s, v in price.items()}))
for n, P in (('net', net), ('v2', v2), ('limit', limit), ('64 evenly spread futures', e64)): print(f'   {n} - best', ci({i: P[i, 6] - known[i, 6] - price[i[:6]] for i in I}))
B5 = [l.split(',') for l in op('best5.csv')]; print(f'five holes, exact, {len(B5)} starts: best - known', ci({p[0] + '.': float(p[3]) - float(p[2]) for p in B5}))
def share(a, b, c, d, I, less=lambda i: 0):
    k = {}
    for i in I: k.setdefault(i[:6], []).append((a[i, d] - b[i, d] - less(i), a[i, d] - c[i, d]))
    k = [tuple(map(sum, zip(*v))) for v in k.values()]; m = lambda z: sum(x for x, _ in z) / sum(y for _, y in z); random.seed(2); b = sorted(m(random.choices(k, k=len(k))) for _ in range(4000)); return f'{100 * m(k):.0f}% [{100 * b[100]:.0f}, {100 * b[3899]:.0f}]'
print('share of net - known that a legal player could avoid: six holes, exact', share(net, known, known, 6, I, lambda i: price[i[:6]]), *(f'; {d} holes, at least {share(net, limit, known, d, [i for i, e in limit if e == d])}' for d in (8, 9)))
for a, b in ((6, 8), (6, 9), (8, 9)):
    I = [i for i, e in limit if e == b and (i, a) in limit]; g = lambda x, y=None: ci({i: x[i, b] - x[i, a] - (y[i, b] - y[i, a] if y else 0) for i in I}, b - a)
    print(f'each hole from {a} to {b} ({len(I)} games): known {g(known)}, limit {g(limit)}, net {g(net)}; limit - known grows {g(limit, known)}, net - limit grows {g(net, limit)}')
for d in (7, 8):
    I = [i for i, e in cut if e == d]; print(f'the search that is cut off too early, {d} holes, {len(I)} of 1000 games: net - it', at(net, cut, d, I), end='')
    J = [i for i in I if (i, d) in limit]; print('; limit - it', at(limit, cut, d, J), len(J) if J else '') if J else print()
A = {6: 'e6', 8: 'e8', 10: 'e10'}; g = lambda f: {(i, int(d)): int(t.split(',')[-1]) for i, d, t in (l.split() for l in op('first/' + f))}; N1, V1 = g('v2wide48net.txt'), g('v2wide.txt')
for d in A:
    L1 = rows(f'first/limit{d}.csv', d, 2); I = [i for i, _ in L1]; print(f'first run, {d} holes, {len(I)} of 100 games: net - it', at(N1, L1, d, I), '| v2 - it', at(V1, L1, d, I))
T = {i: list(map(int, t.split(','))) for i, d, t in (l.split() for l in op('first/v2wide48net.txt')) if d == '100'}; print('first ten holes of a whole game, net', S.mean(t[9] for t in T.values()), 'and a game of ten holes', S.mean(N1[i, 10] for i in T))

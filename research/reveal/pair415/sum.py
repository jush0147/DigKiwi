from collections import defaultdict
first = {}
for l in open('worlds.txt'):
    a, b, u, *m = l.split()
    first[int(a), int(b), u] = {(v[0], tuple(int(c) for c in v[2:].split(':'))) for v in m}
def best(key):
    g = defaultdict(lambda: defaultdict(int))
    for w, s in first.items():
        for m in s: g[key(w)][m] += 1
    return sum(max(n.values()) for n in g.values())
won = [w for w in first if first[w]]
print(len(first), 'worlds,', len(won), 'can be done')
for name, key in (('nothing', lambda w: 0), ('U', lambda w: w[2]), ('A', lambda w: w[0]), ('B', lambda w: w[1]), ('A and U', lambda w: (w[0], w[2])), ('B and U', lambda w: (w[1], w[2])),
                  ('A and B', lambda w: w[:2]), ('all', lambda w: w), ('only: B = 7 and A in 4, 5, 6', lambda w: w[1] == 7 and w[0] in (4, 5, 6))):
    print('first lock sees', name, best(key))
cols = lambda z: sorted({c % 10 for c in z})
for a, b in ((4, 7), (4, 0), (0, 7)):
    print((a, b), 'U = O:', sorted((p, cols(z)) for p, z in first[a, b, 'O']))
for name, c in (('left', [0, 1]), ('right', [8, 9])):
    can = {w for w in won if any(p == 'O' and cols(z) == c for p, z in first[w])}
    print('O far', name, len(can), 'missing', sorted(set(won) - can) if len(can) > 90 else '')
print('first locks that win somewhere', len(set().union(*first.values())))

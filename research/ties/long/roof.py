"""roof.py BOARDS SIX ELEVEN     Fewest locks with six and with eleven rows allowed above the garbage, by the height of the board. True pieces and holes known: not a live result."""
import sys, collections
B, X, Y = ([l.split() for l in open(f)] for f in sys.argv[1:4]); assert len(B) == len(X) == len(Y)
D = collections.defaultdict(lambda: [0, 0, 0, 0])
for b, p, q in zip(B, X, Y):
    u, v = int(p[4]), int(q[4])
    for k in (str(len(b[0].split('/'))), 'all'):
        t = D[k]; t[3] += 1
        if u >= 0 and v >= 0: t[0] += 1; t[1] += u != v; t[2] += u - v; assert v <= u
print(X[0][0], 'holes |', '; '.join(f'height {k}: {t[1]} of {t[0]} lower, {t[2]} locks ({t[3] - t[0]} unsolved)' for k, t in sorted(D.items())))

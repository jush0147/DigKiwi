"""map.py OUT..     Which measured lock each player of `bench_choice` takes: lines `seed, lock, NAME=-1 for that lock and 0 for the others,..` for `grade.py`; a lock nobody measured gives -2 for none and is counted on stderr."""
import sys, json, collections
T = 'IOTSZJL'
SPAWN = {'I': [(1, 0), (1, 1), (1, 2), (1, 3)], 'O': [(1, 1), (1, 2), (2, 1), (2, 2)], 'T': [(1, 0), (1, 1), (1, 2), (2, 1)], 'S': [(1, 0), (1, 1), (2, 1), (2, 2)], 'Z': [(1, 1), (1, 2), (2, 0), (2, 1)], 'J': [(1, 0), (1, 1), (1, 2), (2, 0)], 'L': [(1, 0), (1, 1), (1, 2), (2, 2)]}
def cells(p, r):
    c = SPAWN[p]                                                # (row up, column)
    for _ in range(r): c = [(-x, y) for y, x in c]              # a quarter turn clockwise
    y, x = min(a for a, _ in c), min(b for _, b in c); return [(a - y, b - x) for a, b in c]
SHAPE = {(p, r): cells(p, r) for p in T for r in range(4)}
def after(o, d):
    rows = list(o['rows']); g = o['garbage_rows']
    for y, x in SHAPE[d['piece'], d['rotation']]:
        y += d['row']; x += d['column']; assert not rows[y] >> x & 1, 'overlap'; rows[y] |= 1 << x
    dig = any(r == 1023 for r in rows[:g]); rest = [r for r in rows[g:] if r != 1023]
    return sum(r << 10 * i for i, r in enumerate(rest)), T.index(o['current'] if d['inputs'][0] == 'Hold' else o['hold']), int(dig)
gone = collections.Counter(); n = 0
for f in sys.argv[1:]:
    for l in open(f):
        s, t, v, o, *w = l.rstrip('\n').split('\t'); o = json.loads(o); v = [tuple(int(x) for x in q.split(',')[:3]) for q in v.split(';')]; line = [s, t]; n += 1
        for x in w:
            name, rest = x.split('=', 1); ms, d = rest.split(' ', 1); d = json.loads(d); a = after(o, d) if d['action'] == 'play' else None
            if a not in v: gone[name] += 1
            line.append(f'{name}=' + ','.join('-1' if q == a else '0' if a in v else 'nan' for q in v)); line.append(f't{name}=' + ','.join([ms] * len(v)))
        print('\t'.join(line))
print(n, 'boards; a lock that was not measured:', dict(gone), file=sys.stderr)

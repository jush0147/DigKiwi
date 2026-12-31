"""boards.py NAME=FILE..     Where players live. FILE: a trace of digkiwi-play (.jsonl), lines of fresh_play (.tsv) or lists of boards from `limit search` with BOARDS=1 (.txt).
Prints the mean of a few plain numbers over the middle of the games (locks 30 to 140), their spread and the distance between players: total variation of the joint
histogram of height, cells, gaps and lean (0: same boards, 1: nothing in common), next to the distance between two random halves (by game) of one player."""
import sys, json, glob, random, collections
R = 1023
def cap_of(o):
    r = o['rows'][o['garbage_rows']:]; return [x for x in r]
def feats(rows):
    rows = [x for x in rows if x]; cells = sum(bin(x).count('1') for x in rows)
    p = 0; gaps = 0
    for x in reversed(rows): p |= x; gaps += bin(p & ~x).count('1')
    col = [max([y + 1 for y, x in enumerate(rows) if x >> c & 1], default=0) for c in range(10)]
    bump = sum(abs(a - b) for a, b in zip(col, col[1:])); left = sum(col[:5]) - sum(col[5:]); mid = sum(col[3:7]) / 4 - (sum(col[:3]) + sum(col[7:])) / 6
    return dict(height=max(col), cells=cells, gaps=gaps, bump=bump, lean=abs(left), mid=mid)
def games(f):
    out = collections.defaultdict(list)
    for g in sorted(glob.glob(f)) if '*' in f else [f]:
        if g.endswith('.jsonl'):
            for l in open(g):
                d = json.loads(l)
                if 'observation' in d: out[g].append(cap_of(d['observation']))
        elif g.endswith('.txt'):
            for k, l in enumerate(open(g)): out[k] = [[int(x) >> 10 * y & R for y in range(7)] for x in l.split()]
        else:
            for l in open(g):
                v = l.split('\t')
                if v[1] != 'end': out[v[0]].append(cap_of(json.loads(v[2])))
    return [[feats(b) for b in x[30:140]] for x in out.values()]
def key(f): return min(f['height'], 6), f['cells'] // 4, min(f['gaps'], 3), min(f['lean'] // 3, 3)
def hist(gs):
    c = collections.Counter(key(f) for g in gs for f in g); n = sum(c.values()); return {k: v / n for k, v in c.items()}
def tv(a, b): return sum(abs(a.get(k, 0) - b.get(k, 0)) for k in set(a) | set(b)) / 2
if __name__ == '__main__':
    P = {}
    for x in sys.argv[1:]: n, f = x.split('=', 1); P[n] = games(f)
    names = ['height', 'cells', 'gaps', 'bump', 'lean', 'mid']
    print('player games boards ' + ' '.join(names))
    for n, gs in P.items():
        fs = [f for g in gs for f in g]
        print(n, len(gs), len(fs), ' '.join(f"{sum(f[k] for f in fs)/len(fs):.2f}" for k in names))
    random.seed(1); print('\ndistance, on the diagonal between random halves of one player')
    for a in P:
        row = []
        for b in P:
            if a == b:
                v = []
                for _ in range(10): g = P[a][:]; random.shuffle(g); v.append(tv(hist(g[::2]), hist(g[1::2])))
                row.append(sum(v) / 10)
            else: row.append(tv(hist(P[a]), hist(P[b])))
        print(f'{a:12}', ' '.join(f'{x:.2f}' for x in row))

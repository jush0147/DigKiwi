"""read.py WORDS BOARDS.json BOARD29.csv     Does the lock the shipped player likes follow the visible fifth hole? See PLAN.md."""
import sys, json, csv, collections, numpy as np
W = collections.defaultdict(dict)
for l in open(sys.argv[1]):
    k, h, *v = l.rstrip('\n').split('\t'); W[k][int(h)] = np.array([np.fromstring(x, sep=',').mean() / 1000 for x in v])
meta = json.load(open(sys.argv[2]))
rows = {(r['piece'], r['rotation'], r['x'], r['y']): r for r in csv.DictReader(open(sys.argv[3]))}
T = 'IOTSZJL'; tot = 0; best = 0
moves = [tuple(m.split('/')) for m in meta['b29']]
name = lambda m: f"{T[int(m[0])]} turned {m[1]} at {m[2]}"
for h, c in sorted(W['b29'].items()):
    s = [int(rows[T[int(m[0])], m[1], m[2], m[3]][f'h{h}']) for m in moves]; i = int(np.argmin(c)); tot += s[i]; best += max(s)
    print(f'fifth hole {h}: likes {name(moves[i])}, {s[i]} of 30 (best {max(s)}); second {name(moves[int(np.argsort(c)[1])])}, {np.sort(c)[1] - c.min():.3f} rows dearer')
print(f'board 29: {tot} of 270, best possible {best}, best single lock 240')
good = bad = tie = 0; full = [0, 0]; point = collections.defaultdict(list); flips = [0, 0]; got = top = 0; sizes = []
for k, d in W.items():
    if k == 'b29': continue
    S = meta[k]; n = len(S)
    for h, c in d.items(): s = [S[i][h] for i in range(n)]; got += s[int(np.argmin(c))]; top += max(s)
    for a in range(n):
        for b in range(a + 1, n):
            D = {h: S[a][h] - S[b][h] for h in d}; m = max(max(S[a][h] or 0, S[b][h] or 0) for h in d); full_ = max(x[h] for x in S for h in d)
            for h, c in d.items():
                if D[h] == 0: tie += 1; continue
                r = (c[b] - c[a]) * D[h] > 0; good += r; bad += not r; point[k].append(r); sizes.append((abs(D[h]), abs(c[a] - c[b]), r))
                if min(S[a][h], S[b][h]) == 0 and max(S[a][h], S[b][h]) == full_: full[0] += r; full[1] += 1
            if min(D.values()) < 0 < max(D.values()):
                up = np.mean([d[h][b] - d[h][a] for h in d if D[h] > 0]); down = np.mean([d[h][b] - d[h][a] for h in d if D[h] < 0]); flips[0] += up > down; flips[1] += 1
v = [np.array(x, float) for x in point.values()]; g = np.random.default_rng(1); B = [(lambda p: sum(x.sum() for x in p) / sum(len(x) for x in p))([v[i] for i in g.integers(0, len(v), len(v))]) for _ in range(5000)]
print(f'sweep: {len(W) - 1} decisions, {good + bad} comparisons with different scores ({tie} even): the player sides with the higher score in {good / (good + bad):.1%} [{np.percentile(B, 2.5):.1%}, {np.percentile(B, 97.5):.1%}] (decisions redrawn)')
print(f'all against nothing: {full[0]} of {full[1]}; pairs whose order flips with the hole: preference moves the right way in {flips[0]} of {flips[1]}')
print(f'score of the lock it likes best: {got} of {top}')
z = np.array(sizes); print('where it sides against the score it is by', f'{z[z[:, 2] == 0, 1].mean():.3f} rows on average; where with it, {z[z[:, 2] == 1, 1].mean():.3f}')

"""correct.py DIR   A linear correction of V2 Wide's word, learned on the boards of `headroom`, graded on those of `headroom_check`, which it never saw.
The word is a192 (each lock planned by itself in 192 futures); the correction reads the honest word h1024:2:256 and plain features of the board.
DIR: main.csv many.tsv words.tsv honest.tsv (learned from) and check.csv cmany.tsv cwords.tsv chonest.tsv (graded on)."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, hidden as h
S = sys.argv[1].rstrip('/') + '/'; P = 'IJLOSTZ'; H = 'h1024:2:256'
def load(costs, boards, *said):
    B = h.measured(S + costs); W = {}; D = []
    for f in said:
        for b, x in w.words([S + f]).items(): W.setdefault(b, {}).update(x)
    for l in open(S + boards):
        s, t, v, o = l.rstrip('\n').split('\t'); k = s, int(t); D.append((k, *B[k], np.array([row(*map(int, x.split(',')[:3]), json.loads(o), W[k], j) for j, x in enumerate(v.split(';'))])))
    return B, D
def row(cap, hand, dig, o, W, j):
    g = o['garbage_rows']; holes = [int(np.log2(1023 & ~o['rows'][g - 1 - d])) for d in range(g)][dig:]; b = np.array([[cap >> 10 * y + x & 1 for x in range(10)] for y in range(6)])
    top = [max([y + 1 for y in range(6) if b[y, x]], default=0) for x in range(10)]; cells = int(b.sum()); cover = sum(top) - cells; before = sum(bin(x).count('1') for x in o['rows'][g:]); lines = 0 if dig else (before + 4 - cells) // 10
    sight = max(3, g - 1) if dig else (g if lines else 9); hid = max(0, 8 - sight); a = W['a192'][j]; q = np.array(W[H]); q = np.where(np.isfinite(q) & (q < 12), q, np.nan); q = q[j] if np.isfinite(q[j]) else np.nanmax(q) + 1 if np.isfinite(q).any() else 0.
    x = [a, q, dig, cells, max(top), cover, sum(abs(top[i] - top[i + 1]) for i in range(9)), b[1:].sum(), b[2:].sum()]
    for i in range(3): x += [top[holes[i]], b[:, holes[i]].sum()] if i < len(holes) else [0, 0]
    x += [sum(max(0, min(top[c - 1] if c else 6, top[c + 1] if c < 9 else 6) - top[c]) for c in range(10))] + [hand == i for i in range(7)] + [len(holes), hid, hid * hid, lines, dig * (o['current'], o['hold'], o['next'][0]).count('L')]
    return np.array(x + [dig * (cells - 10), cells ** 2 / 50, cover ** 2 / 5, max(top) ** 2 / 5, hid * cells / 10], float)
def learn(D, lam=30.):
    X, y, s = [], [], []
    for _, said, c, x in D:
        for j in range(1, len(said)): d = c[j] - c[0][:len(c[j])]; X.append(x[j] - x[0]); y.append(d.mean()); s.append(np.exp(-max(0, said[j]) / .3) / (d.var(ddof=1) / len(d) + .013))
    X, y, s = map(np.array, (X, y, s)); sc = X.std(0) + 1e-9; X = X / sc; return np.linalg.solve((X * s[:, None]).T @ X + lam * s.mean() * np.eye(X.shape[1]), (X * s[:, None]).T @ y) / sc
def grade(B, D, pick, name):
    keys = list(B); at, k, R = w.weigh([b[0] for b in keys]); pos = {b: i for i, b in enumerate(keys)}; g = np.zeros(len(keys)); n = 0
    for key, said, c, x in D:
        i, j = int(np.argmin(x[:, 0])), pick(x); m = min(len(c[i]), len(c[j])); g[pos[key]] = (c[i][:m] - c[j][:m]).mean() if i != j else 0.; n += i != j
    v = np.array(w.ratio(g, np.ones(len(keys)), at, k, R)) * 100 / w.PACE; print(f'  {name:42} another lock on {100 * n / len(keys):4.1f}% of the boards, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}] of the pace against the lock that a192 likes best')
if __name__ == '__main__':
    B, D = load('main.csv', 'many.tsv', 'words.tsv', 'honest.tsv'); u = sorted({d[0][0] for d in D}); print(f'learned from {len(D)} boards of {len(u)} walks'); r = np.random.default_rng(0); f = {x: i % 8 for i, x in enumerate(r.permutation(u))}; b = {q: learn([d for d in D if f[d[0][0]] != q]) for q in range(8)}
    keyof = {id(d[3]): f[d[0][0]] for d in D}; grade(B, D, lambda x: int(np.argmin(x @ b[keyof[id(x)]])), 'on the same boards, walks left out in turn')
    if os.path.exists(S + 'chonest.tsv'):
        b = learn(D); C, E = load('check.csv', 'cmany.tsv', 'cwords.tsv', 'chonest.tsv'); print(f'graded on {len(E)} boards of {len({d[0][0] for d in E})} other walks'); grade(C, E, lambda x: int(np.argmin(x @ b)), 'MAIN: the correction, new walks')
        grade(C, E, lambda x: int(np.argmin(x[:, 0] + x[:, 1])), 'half a192, half honest word'); grade(C, E, lambda x: int(np.argmin(x[:, 1])), 'honest word alone')
        c = learn([(k, s, y, np.c_[x[:, :1], x[:, 2:]]) for k, s, y, x in D]); grade(C, E, lambda x: int(np.argmin(np.c_[x[:, :1], x[:, 2:]] @ c)), 'the correction without the honest word')

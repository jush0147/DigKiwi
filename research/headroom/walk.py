"""walk.py DIR 'WALKS' [EPOCHS [OUT]]   Learn from ordinary walks how far off V2 Wide's word is, and grade the corrected word on the measured boards.
WALKS: files of headroom_walk. DIR: main.csv many.tsv words.tsv honest.tsv and check.csv cmany.tsv cwords.tsv chonest.tsv, none of them learned from.
A lesson: what eight locks really cost, with half the luck of the reveals off, plus the word after them, less the word before them."""
import sys, os, glob, json, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, correct as C
S = sys.argv[1].rstrip('/') + '/'; N, LUCK, PACE = int(os.environ.get('N', 8)), .53, .535; T = [('one', '<u8'), ('two', '<u8'), ('w', '<i2'), ('l', '<i2')]
def parts(cap, hand, dig, holes, q, bag, lines):
    """Arrays over locks: board after the lock, Hold, dig, nine hole columns (15 none), five pieces in sight, the rest of the bag, lines cleared."""
    n = len(cap); b = ((cap[:, None] >> np.arange(60, dtype=np.uint64)) & np.uint64(1)).astype(np.float32).reshape(n, 6, 10); y = np.arange(1, 7)[None, :, None]
    top = (b * y).max(1); cells = b.sum((1, 2)); cover = top.sum(1) - cells; rows = (holes < 10).sum(1); before = rows + dig; sight = np.where(dig > 0, np.maximum(3, before - 1), np.where(lines > 0, before, 9)); hid = np.maximum(0, 8 - sight)
    X = [dig, cells, top.max(1), cover, np.abs(np.diff(top)).sum(1), b[:, 1:].sum((1, 2)), b[:, 2:].sum((1, 2))]; at = np.arange(n)
    for i in range(3): h = np.minimum(holes[:, i], 9); ok = holes[:, i] < 10; X += [np.where(ok, top[at, h], 0), np.where(ok, b.sum(1)[at, h], 0)]
    side = np.minimum(np.c_[np.full(n, 6), top[:, :-1]], np.c_[top[:, 1:], np.full(n, 6)]); X += [np.maximum(0, side - top).sum(1)] + [hand == i for i in range(7)] + [rows, hid, hid * hid, lines]
    X += [dig * (cells - 10), cells ** 2 / 50, cover ** 2 / 5, top.max(1) ** 2 / 5, hid * cells / 10]
    raw = [b.reshape(n, 60)] + [(holes[:, i:i + 1] == np.arange(10)) for i in range(9)] + [(q[:, i:i + 1] == np.arange(7)) for i in range(5)] + [((bag[:, None] >> np.arange(7)) & 1)]
    return np.stack(X, 1).astype(np.float32), np.concatenate(raw, 1).astype(np.float32)
def read(f):
    b = open(f, 'rb').read(); a = np.frombuffer(b[:len(b) // 20 * 20], dtype=T); one, two = a['one'], a['two']; g = lambda x, s, k: ((x >> np.uint64(s)) & np.uint64((1 << k) - 1)).astype(np.int64)
    dig = g(one, 63, 1); fresh = g(two, 61, 1); said = a['w'] / 1000.; luck = a['l'] / 1000.
    X, R = parts(one & np.uint64((1 << 60) - 1), g(one, 60, 3), dig, np.stack([g(two, 4 * i, 4) for i in range(9)], 1), np.stack([g(two, 36 + 3 * i, 3) for i in range(5)], 1), g(two, 51, 7), g(two, 58, 3))
    p = np.r_[0, np.cumsum(PACE - dig + LUCK * luck)]; n = len(a) - N; y = p[N:-1] - p[:-N - 1] + said[N:] - said[:-N]; r = np.cumsum(fresh); ok = (r[N:] == r[:-N]) & (said[:-N] < 10) & (said[N:] < 10)
    return X[:n][ok], R[:n][ok], y[ok].astype(np.float32), said[:n][ok].astype(np.float32)
def boards(costs, many, *said):
    """The measured boards with the same inputs, one row a lock tried."""
    B, D = C.load(costs, many, *said); out = []; O = {}
    for l in open(S + many): s, t, v, o = l.rstrip('\n').split('\t'); O[s, int(t)] = v, json.loads(o)
    for key, s, c, x in D:
        v, o = O[key]; v = [list(map(int, z.split(',')[:3])) for z in v.split(';')]; g = o['garbage_rows']; hs = [int(np.log2(1023 & ~o['rows'][g - 1 - d])) for d in range(g)]; k = len(v); P = 'IOTSZJL'
        cap, hand, dig = (np.array(z) for z in zip(*v)); holes = np.full((k, 9), 15)
        for i in range(k): h = hs[dig[i]:]; holes[i, :len(h)] = h
        before = sum(bin(z).count('1') for z in o['rows'][g:]); lines = np.where(dig > 0, 0, (before + 4 - np.array([bin(z).count('1') for z in cap])) // 10)
        n = o['locked'] % 7; bag = 127 & ~sum(1 << P.index(z) for z in [o['current'], *o['next']][6 - n:])      # what is left of the bag behind the seven in sight
        out.append((key, *parts(cap.astype(np.uint64), hand, dig, holes, np.tile([P.index(z) for z in o['next']], (k, 1)), np.full(k, bag), lines), x[:, 0].astype(np.float32)))
    return B, D, out
def ridge(X, y, lam=30.):
    m, sc = X.mean(0), X.std(0) + 1e-6; Z = (X - m) / sc; b = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y.mean())); return lambda Q: ((Q - m) / sc) @ b
def net(X, R, y, keep, epochs, wide=256, drop=.1, seed=0):
    """A small network on top of the ridge: what the ridge leaves. `keep` marks the walks held out, which decide when to stop."""
    torch.manual_seed(seed); torch.set_num_threads(4); m, sc = X.mean(0), X.std(0) + 1e-6; f = lambda X, R: torch.from_numpy(np.c_[(X - m) / sc, R].astype(np.float32)); Z, t = f(X, R), torch.from_numpy(y.astype(np.float32)); tr, te = np.flatnonzero(~keep), np.flatnonzero(keep)
    g = torch.nn.Sequential(torch.nn.Linear(Z.shape[1], wide), torch.nn.ReLU(), torch.nn.Dropout(drop), torch.nn.Linear(wide, 64), torch.nn.ReLU(), torch.nn.Dropout(drop), torch.nn.Linear(64, 1)); torch.nn.init.zeros_(g[-1].weight); torch.nn.init.zeros_(g[-1].bias)
    o = torch.optim.AdamW(g.parameters(), lr=1e-3, weight_decay=.01); best = (1e9, None, -1); B = 2048; n = epochs * (len(tr) // B + 1); sch = torch.optim.lr_scheduler.OneCycleLR(o, 2e-3, total_steps=n); r = np.random.default_rng(seed)
    for e in range(epochs):
        g.train(); q = r.permutation(tr)
        for i in range(0, len(q), B): j = q[i:i + B]; o.zero_grad(); ((g(Z[j])[:, 0] - t[j]) ** 2).mean().backward(); o.step(); sch.step()
        g.eval()
        with torch.no_grad(): v = ((g(Z[te])[:, 0] - t[te]) ** 2).mean().item()
        if v < best[0]: best = v, {k: x.clone() for k, x in g.state_dict().items()}, e
    g.load_state_dict(best[1]); g.eval(); print(f'    net {wide}: held-out error {best[0]:.5f} at epoch {best[2] + 1} of {epochs}, without it {(t[te] ** 2).mean():.5f}')
    @torch.no_grad()
    def say(X, R): return g(f(X, R))[:, 0].numpy()
    say.weights = [g[i].weight.detach().numpy() if k == 'w' else g[i].bias.detach().numpy() for i in (0, 3, 6) for k in 'wb']; return say
def save(path, X, y, nets, lam=30.):
    """The file that `Fix` in limit.rs reads: means, scales and slopes of the line, then every network."""
    m, sc = X.mean(0), X.std(0) + 1e-6; Z = (X - m) / sc; b = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    with open(path, 'wb') as f: f.write(np.array([X.shape[1], 192, len(nets), 0], '<u4').tobytes()); [f.write(np.ascontiguousarray(a, '<f4').tobytes()) for a in [m, sc, b] + [z for n in nets for z in n.weights]]
def gains(B, out, fix):
    """What picking by the corrected word saves on every board against picking by the word."""
    pos = {b: i for i, b in enumerate(B)}; g = np.zeros(len(B)); n = 0
    for key, X, R, a in out:
        c = B[key][1]; i, j = int(np.argmin(a)), int(np.argmin(a + fix(X, R))); m = min(len(c[i]), len(c[j])); g[pos[key]] = (c[i][:m] - c[j][:m]).mean() if i != j else 0.; n += i != j
    return g, n
if __name__ == '__main__':
    files = sorted(glob.glob(sys.argv[2])); L = [read(f) for f in files]; at = np.concatenate([np.full(len(x[2]), i) for i, x in enumerate(L)]); X, R, y, a = (np.concatenate([x[i] for x in L]) for i in range(4)); y = y - y.mean()
    print(f'{len(y)} lessons from {len(files)} walks, spread {y.std():.3f} rows'); keep = at % 10 == 0; line = ridge(X[~keep], y[~keep]); e = lambda p: ((y[keep] - p) ** 2).mean(); print(f'  held-out error: nothing {e(0):.5f}, ridge {e(line(X[keep])):.5f}')
    line = ridge(X, y); fits = {'ridge': lambda X, R: line(X)}; E = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    said = [net(X, R, y - line(X), keep if s == 0 else at % 10 == s, E, seed=s) for s in range(3)]; fits['MAIN: small network'] = lambda X, R: line(X) + np.mean([f(X, R) for f in said], 0)
    if len(sys.argv) > 4: save(sys.argv[4], X, y, said)
    M = [boards('main.csv', 'many.tsv', 'words.tsv', 'honest.tsv'), boards('check.csv', 'cmany.tsv', 'cwords.tsv', 'chonest.tsv')]
    for name, fix in fits.items():
        G = [gains(B, out, fix) for B, D, out in M]
        for title, use in (('both sets', (0, 1)), ('main set', (0,)), ('other walks', (1,))):
            g = np.concatenate([G[i][0] for i in use]); names = [f'{i} {b[0]}' for i in use for b in M[i][0]]; t, k, W = w.weigh(names); v = np.array(w.ratio(g, np.ones(len(g)), t, k, W)) * 100 / w.PACE
            print(f'{name:20} {title:12} another lock on {100 * sum(G[i][1] for i in use) / len(g):4.1f}% of {len(g)} boards, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}] of the pace')

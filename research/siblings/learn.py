"""learn.py LESSONS.. --exam DIR [--out NET] [--epochs N] [--part F] [--wide A,B]
Learn how far apart the first locks of ONE board really are, from the lessons of `siblings`, and grade the corrected word on boards that were measured with 48 futures each (`headroom`, never learned from).
The net sees what the player sees: the board before and after the lock, Hold, Current and Next, the bag, the holes in sight and V2 Wide's own word. Only differences inside a board count, so nothing is wasted on
how dear a board is as such. Every tenth file is kept out of the learning; it decides when to stop. DIR holds main.csv many.tsv check.csv cmany.tsv of #212."""
import argparse, json, struct, sys, time
import numpy as np, torch
PACE, GAP, FAN = .54, .6, 5
MIRROR = np.array([0, 1, 2, 4, 3, 6, 5])          # I O T S Z J L
bits = lambda v, n: ((v[:, None] >> np.arange(n, dtype=np.uint64)) & np.uint64(1)).astype(np.uint8)

def read(path, futures=4):
    """Arrays: per board (cells, second word), per lock (board number, first word, word, costs)."""
    b = open(path, 'rb').read()
    head, lock, p, n = [], [], 0, len(b)
    size = 10 + 2 * futures
    while p + 16 <= n:
        one, two = struct.unpack_from('<QQ', b, p)
        k = one >> 60
        if p + 16 + k * size > n:
            break
        head.append((one & (1 << 60) - 1, two, k))
        lock.append(b[p + 16:p + 16 + k * size])
        p += 16 + k * size
    h = np.array([x[:2] for x in head], np.uint64)
    k = np.array([x[2] for x in head])
    a = np.frombuffer(b''.join(lock), np.dtype([('one', '<u8'), ('said', '<i2'), ('cost', '<i2', (futures,))]))
    return h, k, a['one'], a['said'] / 1000., a['cost'] / 1000.

def inputs(h, at, one, said):
    """One row a lock. `at`: its board."""
    cap, two = h[at, 0], h[at, 1]
    g = lambda s, k: ((two >> np.uint64(s)) & np.uint64((1 << k) - 1)).astype(np.int64)
    hot = lambda v, n: (v[:, None] == np.arange(n)).astype(np.uint8)
    after, hand, dig = one & np.uint64((1 << 60) - 1), ((one >> np.uint64(60)) & np.uint64(7)).astype(np.int64), (one >> np.uint64(63)).astype(np.uint8)
    holes = np.stack([g(28 + 4 * i, 4) for i in range(9)], 1)
    x = [bits(after, 60), bits(cap, 60)] + [hot(holes[:, i], 10) for i in range(9)] + [hot(g(3 * i, 3), 7) for i in range(7)] + [hot(hand, 7), bits(g(21, 7).astype(np.uint64), 7), dig[:, None], hot((holes < 10).sum(1), 10)]
    first = np.r_[True, at[1:] != at[:-1]]
    y = np.c_[said, np.minimum(said, .1), first]
    return np.concatenate(x, 1), y.astype(np.float32)

def mirror(X):
    """The same boards seen in a mirror: columns turned round, S for Z and J for L."""
    n, w = len(X), X.shape[1]
    ix = np.arange(w)
    for s in range(0, 210, 10):
        ix[s:s + 10] = s + np.arange(9, -1, -1)
    for s in range(210, 210 + 7 * 9, 7):
        ix[s:s + 7] = s + MIRROR
    return ix

def plain(X, Y):
    """A few plain numbers of the board after the lock, from the bits."""
    b = X[:, :60].reshape(-1, 6, 10).float()
    r = torch.arange(1, 7, dtype=torch.float32)[None, :, None]
    top = (b * r).amax(1)
    cells = b.sum((1, 2))
    h = X[:, 120:210].reshape(-1, 9, 10).float()
    dig = X[:, 280].float()
    seen = h.sum((1, 2))
    # the holes that count after the lock
    h = torch.where(dig[:, None, None] > 0, torch.cat([h[:, 1:], h[:, :1] * 0], 1), h)[:, :5]
    over, cover = (h * top[:, None]).sum(2), (h * b.sum(1)[:, None]).sum(2)
    rough = (top[:, 1:] - top[:, :-1]).abs().sum(1)
    return torch.cat([torch.stack([cells / 10, top.amax(1) / 3, (top.sum(1) - cells) / 5, rough / 8, (9 - seen) / 3, dig * (9 - seen) / 3], 1), over / 3, cover / 3, Y * torch.tensor([2., 10., 1.])], 1)

class Net(torch.nn.Module):
    def __init__(s, n, wide):
        super().__init__()
        z = [n, *wide]
        s.l = torch.nn.ModuleList(torch.nn.Linear(a, b) for a, b in zip(z, z[1:]))
        s.o = torch.nn.Linear(z[-1], 1)
        torch.nn.init.zeros_(s.o.weight)
        s.a = torch.nn.Parameter(torch.tensor([.7, 0., 0.]))
        s.drop = torch.nn.Dropout(.1)
    def forward(s, X, Y):
        h = torch.cat([X.float(), plain(X, Y)], 1)
        for l in s.l:
            h = s.drop(torch.relu(l(h)))
        return s.o(h)[:, 0] + (Y * s.a).sum(1)

def inside(v, at, n):
    """What is left once the mean of each board is taken off."""
    k = torch.zeros(n).index_add_(0, at, torch.ones_like(v))
    return v - (torch.zeros(n).index_add_(0, at, v) / k)[at]

def starts(k):
    return np.r_[0, np.cumsum(k)]

def exam(D):
    """The measured boards in the same form: inputs, board numbers, costs, walks."""
    P = 'IOTSZJL'
    out = []
    for costs, boards in (('main.csv', 'many.tsv'), ('check.csv', 'cmany.tsv')):
        B = {}
        for l in open(f'{D}/{costs}'):
            head, *rest = l.rstrip('\n').split('|')[0].split(';')
            s, t = head.split(',')[:2]
            v = [list(map(float, r.split(','))) for r in rest]
            B[s, int(t)] = [r[0] for r in v], [np.array(r[1:]) / 1000 for r in v]
        O = {}
        for l in open(f'{D}/{boards}'):
            s, t, v, o = l.rstrip('\n').split('\t')
            O[s, int(t)] = [list(map(int, x.split(',')[:3])) for x in v.split(';')], json.loads(o)
        H, K, one, said, C, W = [], [], [], [], [], []
        for key, (a, c) in B.items():
            W.append(costs + key[0])
            if key not in O or len(a) < 2:
                H.append((0, 0)); K.append(0); C.append(None)
                continue
            v, o = O[key]
            assert len(v) == len(a)
            g = o['garbage_rows']
            hs = [int(np.log2(1023 & ~o['rows'][g - 1 - d])) for d in range(g)] + [15] * (9 - g)
            q = [P.index(z) for z in (o['hold'], o['current'], *o['next'])]
            n = o['locked'] % 7
            bag = 127 & ~sum(1 << P.index(z) for z in [o['current'], *o['next']][6 - n:])
            cap = sum(r << 10 * i for i, r in enumerate(o['rows'][g:g + 6]))
            use = [i for i, x in enumerate(a) if x <= GAP][:FAN]
            H.append((cap, sum(p << 3 * i for i, p in enumerate(q)) | bag << 21 | sum(x << 28 + 4 * i for i, x in enumerate(hs))))
            K.append(len(use)); C.append([c[i] for i in use])
            one += [v[i][0] | v[i][1] << 60 | v[i][2] << 63 for i in use]
            said += [a[i] for i in use]
        h, k = np.array(H, np.uint64), np.array(K)
        at = np.repeat(np.arange(len(k)), k)
        out.append((*inputs(h, at, np.array(one, np.uint64), np.array(said)), k, C, W))
    return out

def interval(g, names, n=10000):
    """Mean and 95% interval, whole walks drawn again."""
    _, at = np.unique(names, return_inverse=True)
    m = at.max() + 1
    R = np.random.default_rng(1).multinomial(m, np.ones(m) / m, n)
    r = (R @ np.bincount(at, g, m)) / (R @ np.bincount(at, minlength=m))
    return g.mean(), *np.percentile(r, [2.5, 97.5])

@torch.no_grad()
def say(nets, X, Y):
    """The corrected word, the mean over the nets and over the mirror."""
    ix = mirror(X)
    X, Z, Y = torch.from_numpy(X), torch.from_numpy(X[:, ix]), torch.from_numpy(Y)
    out = 0
    for f in nets:
        f.eval()
        out = out + sum(torch.cat([f(U[i:i + 65536], Y[i:i + 65536]) for i in range(0, len(U), 65536)]) for U in (X, Z))
    return out.numpy() / 2 / len(nets)

def grade(nets, E, note=''):
    for name, sets in (('exam, all', E), ('  first walks', E[:1]), ('  other walks', E[1:])):
        G, W, n, r = [], [], 0, []
        for X, Y, k, C, w in sets:
            f, s = say(nets, X, Y), starts(k)
            for i in range(len(k)):
                j = int(np.argmin(f[s[i]:s[i + 1]])) if k[i] > 1 else 0
                if j:
                    m = min(len(C[i][0]), len(C[i][j])); G.append((C[i][0][:m] - C[i][j][:m]).mean()); n += 1
                else:
                    G.append(0.)
                if k[i] > 1:
                    u = [z for z in range(k[i]) if len(C[i][z]) == len(C[i][0])]
                    c, a, e = (np.array([v[z] for z in u]) for v in ([x.mean() for x in C[i]], Y[s[i]:s[i + 1], 0], f[s[i]:s[i + 1]]))
                    if len(u) > 1:
                        r.append([((c - c.mean()) - (q - q.mean())) @ ((c - c.mean()) - (q - q.mean())) for q in (a, e)] + [len(u) - 1])
            W += w
        v, r = np.array(interval(np.array(G), W)) * 100 / PACE, np.array(r).sum(0)
        print(f'{note}{name}: another lock on {100 * n / len(G):.1f}% of {len(G)} boards, saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}] of the pace; error of the word {(r[0] / r[2]) ** .5:.3f} -> {(r[1] / r[2]) ** .5:.3f} rows', flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('lessons', nargs='+'); p.add_argument('--exam'); p.add_argument('--out'); p.add_argument('--epochs', type=int, default=12)
    p.add_argument('--part', type=float, default=1); p.add_argument('--wide', default='512,128'); p.add_argument('--seeds', type=int, default=1); p.add_argument('--futures', type=int, default=4)
    p.add_argument('--decay', type=float, default=.05); p.add_argument('--rate', type=float, default=1e-3)
    a = p.parse_args()
    torch.set_num_threads(4)
    t0 = time.time()
    H, K, ONE, SAID, COST, HELD = [], [], [], [], [], []
    for i, f in enumerate(sorted(a.lessons)):
        h, k, one, said, cost = read(f, a.futures)
        # one long walk a file: its last tenth is kept out when there are too few files to keep whole ones out
        held = np.arange(len(k)) >= .9 * len(k) if len(a.lessons) < 10 else np.full(len(k), i % 10 == 0)
        if a.part < 1:
            n = int(a.part * len(k)); keep = held | (np.arange(len(k)) < n); lk = np.repeat(keep, k); h, k, held, one, said, cost = h[keep], k[keep], held[keep], one[lk], said[lk], cost[lk]
        H.append(h); K.append(k); ONE.append(one); SAID.append(said); COST.append(cost); HELD.append(held)
    h, k, one, said, cost, held = (np.concatenate(v) for v in (H, K, ONE, SAID, COST, HELD))
    # a lost game costs twenty rows; cut, so that one of them does not outweigh a thousand boards
    at, s = np.repeat(np.arange(len(k)), k), starts(k)
    low = np.minimum.reduceat(cost, s[:-1]); cost = np.minimum(cost, low[at] + 3.)
    X, Y = inputs(h, at, one, said)
    y = cost.mean(1).astype(np.float32)
    ix = torch.from_numpy(mirror(X)); XT, YT, yt = torch.from_numpy(X), torch.from_numpy(Y), torch.from_numpy(y)
    lk, kt = torch.from_numpy(s), torch.from_numpy(k)
    tr, te = np.flatnonzero(~held), np.flatnonzero(held)
    print(f'{len(tr)} boards to learn from, {len(te)} kept out, {len(at) / len(k):.2f} locks each, {time.time() - t0:.0f} s to read', flush=True)
    def batch(b):
        b = torch.from_numpy(np.sort(b)); n = kt[b]
        i = torch.repeat_interleave(lk[b] - torch.cat([torch.zeros(1, dtype=torch.long), n.cumsum(0)[:-1]]), n) + torch.arange(int(n.sum()))
        return i, torch.repeat_interleave(torch.arange(len(b)), n), len(b)
    def held_out(f):
        f.eval()
        with torch.no_grad():
            e = z = g = c = m = 0
            for q in np.array_split(te, max(1, len(te) // 8192)):
                i, w, n = batch(q)
                v = f(XT[i], YT[i]); t = inside(yt[i], w, n)
                e += ((inside(v, w, n) - t) ** 2).sum().item(); z += ((inside(.7 * YT[i, 0], w, n) - t) ** 2).sum().item(); m += len(i) - n
                v, u, at0 = v.numpy(), yt[i].numpy(), starts(kt[torch.from_numpy(np.sort(q))].numpy())
                for x, o in zip(at0, at0[1:]):
                    j = v[x:o].argmin(); g += u[x] - u[x + j]; c += j > 0
        return e / m, z / m, g / len(te), c / len(te)
    nets = []
    E = exam(a.exam) if a.exam else None
    for seed in range(a.seeds):
        torch.manual_seed(seed); r = np.random.default_rng(seed)
        f = Net(X.shape[1] + 19, [int(v) for v in a.wide.split(',')])
        o = torch.optim.AdamW(f.parameters(), lr=a.rate, weight_decay=a.decay)
        size = 1024; steps = a.epochs * (len(tr) // size + 1); sch = torch.optim.lr_scheduler.OneCycleLR(o, a.rate * 2, total_steps=steps)
        best = (1e9, None)
        for ep in range(a.epochs):
            f.train()
            for q in np.array_split(r.permutation(tr), len(tr) // size + 1):
                i, w, n = batch(q)
                x = XT[i]; x = x[:, ix] if r.random() < .5 else x
                o.zero_grad(); loss = ((inside(f(x, YT[i]), w, n) - inside(yt[i], w, n)) ** 2).sum() / (len(i) - n); loss.backward(); o.step(); sch.step()
            e, z, g, c = held_out(f)
            if e < best[0]:
                best = e, {n: v.clone() for n, v in f.state_dict().items()}
            print(f'  net {seed} epoch {ep + 1}: kept out {e:.5f}, word alone {z:.5f}; saves {g:+.5f} rows a board with a choice, another lock on {c:.1%}; {time.time() - t0:.0f} s', flush=True)
        f.load_state_dict(best[1]); nets.append(f)
    if a.out:
        torch.save([f.state_dict() for f in nets], a.out)
    if E:
        grade(nets, E)

if __name__ == '__main__':
    main()

"""learn.py fit LESSONS.. --out NETS        learn; the size is chosen by the lessons kept out, never by the exam. Uses a GPU if there is one.
learn.py exam NETS DIR                    grade once
Learn how far apart the first locks of ONE board really are, from the lessons of `siblings`, and grade the corrected word on boards that were measured with 48 futures each (`headroom`, never learned from).
The net sees what the player sees: the board before and after the lock, Hold, Current and Next, the bag, the holes in sight and V2 Wide's own word. Only differences inside a board count, so nothing is wasted on
how dear a board is as such. Every tenth file is kept out of the learning; it decides when to stop. DIR holds main.csv many.tsv check.csv cmany.tsv of #212."""
import argparse, gzip, json, struct, sys, time
import numpy as np, torch
PACE, GAP, FAN = .54, .6, 5
MIRROR = np.array([0, 1, 2, 4, 3, 6, 5])          # I O T S Z J L
bits = lambda v, n: ((v[:, None] >> np.arange(n, dtype=np.uint64)) & np.uint64(1)).astype(np.uint8)

def read(path, futures=4):
    """Arrays: per board (cells, second word), per lock (board number, first word, word, costs)."""
    b = gzip.open(path).read() if path.endswith('.gz') else open(path, 'rb').read()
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
    r = torch.arange(1, 7, dtype=torch.float32, device=X.device)[None, :, None]
    top = (b * r).amax(1)
    cells = b.sum((1, 2))
    h = X[:, 120:210].reshape(-1, 9, 10).float()
    dig = X[:, 273].float()
    seen = h.sum((1, 2))
    # the holes that count after the lock
    h = torch.where(dig[:, None, None] > 0, torch.cat([h[:, 1:], h[:, :1] * 0], 1), h)[:, :5]
    over, cover = (h * top[:, None]).sum(2), (h * b.sum(1)[:, None]).sum(2)
    rough = (top[:, 1:] - top[:, :-1]).abs().sum(1)
    return torch.cat([torch.stack([cells / 10, top.amax(1) / 3, (top.sum(1) - cells) / 5, rough / 8, (9 - seen) / 3, dig * (9 - seen) / 3], 1), over / 3, cover / 3, Y * torch.tensor([2., 10., 1.], device=X.device)], 1)

def picture(X):
    """The well as a picture of 15 rows (six of cells, nine of garbage) by 10: after the lock and before it, each as what is filled and what is not known; and the walls."""
    b, a = (X[:, i:i + 60].reshape(-1, 6, 10).flip(1).float() for i in (60, 0))
    h = X[:, 120:210].reshape(-1, 9, 10).float()
    g = torch.where(X[:, 273].float()[:, None, None] > 0, torch.cat([h[:, 1:], h[:, :1] * 0], 1), h)
    out = []
    for cells, holes in ((a, g), (b, h)):
        seen = holes.sum(2, keepdim=True).expand(-1, -1, 10)
        out += [torch.cat([cells, seen - holes], 1), torch.cat([cells * 0, 1 - seen], 1)]
    x = torch.nn.functional.pad(torch.stack(out, 1), (1, 1))
    wall = torch.zeros_like(x[:, :1]); wall[..., 0] = wall[..., -1] = 1
    return torch.cat([x, wall], 1)

class Look(torch.nn.Module):
    """`c64x4`: four layers of 64 shapes, three by three, each added to what came before."""
    def __init__(s, word):
        super().__init__()
        c, d = map(int, word[1:].split('x'))
        s.i = torch.nn.Conv2d(5, c, 3, padding=1)
        s.m = torch.nn.ModuleList(torch.nn.Conv2d(c, c, 3, padding=1) for _ in range(d - 1))
        s.e = torch.nn.Conv2d(c, 8, 1)
        s.n = 8 * 15 * 12
    def forward(s, X):
        h = torch.relu(s.i(picture(X)))
        for l in s.m:
            h = h + torch.relu(l(h))
        return torch.relu(s.e(h)).flatten(1)

class Net(torch.nn.Module):
    """`wide`: the sizes of the layers; a first word such as `c64x4` puts a look at the shapes before them."""
    def __init__(s, n, wide):
        super().__init__()
        s.n, s.look = n, None
        if isinstance(wide[0], str):
            s.look, wide = Look(wide[0]), wide[1:]
            n += s.look.n
        z = [n, *wide]
        s.l = torch.nn.ModuleList(torch.nn.Linear(a, b) for a, b in zip(z, z[1:]))
        s.o = torch.nn.Linear(z[-1], 1)
        torch.nn.init.zeros_(s.o.weight)
        s.a = torch.nn.Parameter(torch.tensor([.7, 0., 0.]))
        s.drop = torch.nn.Dropout(.1)
    def forward(s, X, Y):
        h = torch.cat([X.float(), plain(X, Y)] + ([s.look(X)] if s.look else []), 1)
        for l in s.l:
            h = s.drop(torch.relu(l(h)))
        return s.o(h)[:, 0] + (Y * s.a).sum(1)

def inside(v, at, n):
    """What is left once the mean of each board is taken off."""
    z = torch.zeros(n, device=v.device)
    return v - (z.index_add(0, at, v) / z.index_add(0, at, torch.ones_like(v)))[at]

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
        out = out + sum(torch.cat([f(U[i:i + 8192], Y[i:i + 8192]) for i in range(0, len(U), 8192)]) for U in (X, Z))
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

class Lessons:
    """All lessons on the device, with every tenth walk kept out."""
    def __init__(s, files, futures, dev):
        t0, out = time.time(), []
        files = sorted(files)
        for i, f in enumerate(files):
            h, k, one, said, cost = read(f, futures)
            # with too few files the last tenth of each is kept out instead
            held = np.arange(len(k)) >= .9 * len(k) if len(files) < 10 else np.full(len(k), i % 10 == 0)
            out.append((k, cost, held, *inputs(h, np.repeat(np.arange(len(k)), k), one, said)))
        k, cost, held, X, Y = (np.concatenate(v) for v in zip(*out))
        at, first = np.repeat(np.arange(len(k)), k), starts(k)
        # a lost game costs twenty rows; cut, so that one of them does not outweigh a thousand boards
        cost = np.minimum(cost, np.minimum.reduceat(cost, first[:-1])[at] + 3.)
        s.flip = torch.from_numpy(mirror(X)).to(dev)
        s.X, s.Y, s.y = (torch.from_numpy(v).to(dev) for v in (X, Y, cost.mean(1).astype(np.float32)))
        s.first, s.k, s.dev = torch.from_numpy(first).to(dev), torch.from_numpy(k).to(dev), dev
        s.learn, s.kept = np.flatnonzero(~held), np.flatnonzero(held)
        print(f'{len(s.learn)} boards to learn from, {len(s.kept)} kept out, {len(at) / len(k):.2f} locks each, on {dev}, {time.time() - t0:.0f} s to read', flush=True)
    def batch(s, b):
        b = torch.from_numpy(np.sort(b)).to(s.dev)
        n = s.k[b]
        at = torch.repeat_interleave(torch.arange(len(b), device=s.dev), n)
        ends = n.cumsum(0)
        return (s.first[b] - ends + n)[at] + torch.arange(len(at), device=s.dev), at, len(b)
    @torch.no_grad()
    def judge(s, f):
        """On the kept out boards: error inside a board, the same for the bare word, rows saved a board, how often another lock."""
        f.eval()
        e = z = g = c = m = 0
        for q in np.array_split(s.kept, max(1, len(s.kept) // 4096)):
            i, w, n = s.batch(q)
            v, y = f(s.X[i], s.Y[i]), s.y[i]
            t = inside(y, w, n)
            e += ((inside(v, w, n) - t) ** 2).sum().item(); z += ((inside(.7 * s.Y[i, 0], w, n) - t) ** 2).sum().item(); m += len(i) - n
            low = torch.full((n,), 1e9, device=s.dev).scatter_reduce(0, w, v, 'amin')
            pick, own = v == low[w], s.Y[i, 2] > 0
            none = torch.zeros(n, device=s.dev)
            g += (none.index_add(0, w, own * y) - none.index_add(0, w, pick * y) / none.index_add(0, w, pick.float())).sum().item(); c += (pick & ~own).sum().item()
        return e / m, z / m, g / len(s.kept), c / len(s.kept)
    def fit(s, wide, decay, seed, epochs, part=1., rate=2e-3, size=1024):
        torch.manual_seed(seed); r = np.random.default_rng(seed); t0 = time.time()
        f = Net(s.X.shape[1] + 19, wide).to(s.dev)
        o = torch.optim.AdamW(f.parameters(), lr=rate, weight_decay=decay)
        fast = s.dev == 'cuda'
        scale = torch.amp.GradScaler('cuda', enabled=fast)
        learn = s.learn if part >= 1 else np.sort(np.random.default_rng(0).permutation(s.learn)[:int(part * len(s.learn))])
        n = len(learn) // size + 1
        sch = torch.optim.lr_scheduler.OneCycleLR(o, rate, total_steps=epochs * n)
        best = (1e9,)
        for ep in range(epochs):
            f.train()
            for q in np.array_split(r.permutation(learn), n):
                i, w, b = s.batch(q)
                x = s.X[i]
                x = x[:, s.flip] if r.random() < .5 else x
                o.zero_grad(set_to_none=True)
                with torch.autocast(s.dev, torch.float16, enabled=fast):
                    v = f(x, s.Y[i])
                scale.scale(((inside(v.float(), w, b) - inside(s.y[i], w, b)) ** 2).sum() / (len(i) - b)).backward()
                scale.step(o); scale.update(); sch.step()
            v = s.judge(f)
            if v[0] < best[0]:
                best = (*v, ep + 1, {n: x.clone() for n, x in f.state_dict().items()})
        f.load_state_dict(best[5])
        print(f'  {wide} decay {decay} part {part} seed {seed}: kept out {best[0]:.5f} at epoch {best[4]} of {epochs}, bare word {best[1]:.5f}; saves {100 * best[2]:+.3f} hundredths of a row a board with a choice, another lock on {best[3]:.1%}; {time.time() - t0:.0f} s', flush=True)
        return best[0], f

def main():
    p = argparse.ArgumentParser()
    p.add_argument('what', choices=['fit', 'exam']); p.add_argument('files', nargs='+'); p.add_argument('--out')
    p.add_argument('--epochs', type=int, default=12); p.add_argument('--futures', type=int, default=4); p.add_argument('--seeds', type=int, default=3)
    p.add_argument('--sizes', default='256,64;512,128;1024,256;1024,512,128;2048,1024,256;c64x4,256;c96x4,256'); p.add_argument('--decays', default='0.05,1'); p.add_argument('--parts', default='0.1,0.3')
    a = p.parse_args()
    torch.set_num_threads(4)
    if a.what == 'exam':
        nets = []
        for z in torch.load(a.files[0], map_location='cpu', weights_only=True):
            f = Net(z['n'], z['wide']); f.load_state_dict(z['net']); nets.append(f)
        grade(nets, exam(a.files[1]))
        return
    L = Lessons(a.files, a.futures, 'cuda' if torch.cuda.is_available() else 'cpu')
    sizes, decays = [[int(v) if v.isdigit() else v for v in x.split(',')] for x in a.sizes.split(';')], [float(x) for x in a.decays.split(',')]
    print('which size', flush=True)
    tried = [(L.fit(w, d, 0, a.epochs), w, d) for w in sizes for d in (decays if isinstance(w[0], int) else decays[:1])]
    (_, f), w, d = min(tried, key=lambda x: x[0][0])
    print(f'chosen: {w}, decay {d}\nfewer lessons', flush=True)
    for q in [float(x) for x in a.parts.split(',') if x]:
        L.fit(w, d, 0, a.epochs, q)
    print('the rest', flush=True)
    nets = [f] + [L.fit(w, d, s, a.epochs)[1] for s in range(1, a.seeds)]
    torch.save([{'wide': w, 'n': f.n, 'net': {n: v.cpu() for n, v in f.state_dict().items()}} for f in nets], a.out)

if __name__ == '__main__':
    main()

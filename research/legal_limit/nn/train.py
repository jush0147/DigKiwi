"""Trains a dense network on logged boards. Usage: train.py OUT ARCH MINUTES LOG..   (needs LOG.aim)

ARCH is a list of layer widths such as 1024,64. The first layer reads single bits only, so a player
can sum it up from a few rows. The last twentieth of every log is held out, as in exit_value fit.
Env: MIRROR=0 switches the mirrored copies off, RATE and BATCH, MODE=plain|cross|conv|res. FROM is
a finished plain network of the same widths to start from.
"""
import os, sys, time
import numpy as np
import torch
from torch import nn

torch.manual_seed(0)
out, arch, minutes, logs = sys.argv[1], [int(x) for x in sys.argv[2].split(',')], float(sys.argv[3]), sys.argv[4:]
get = lambda k, d: type(d)(os.environ.get(k, d))
rate, batch, mirror, mode = get('RATE', 2e-3), get('BATCH', 4096), get('MIRROR', 1), get('MODE', 'plain')
rec = np.dtype([('cap', '<u8'), ('delta', '<f4'), ('hand', 'u1'), ('bag', 'u1'), ('holes', '<u2')])


def load(f):
    r, y = np.fromfile(f, rec), np.fromfile(f + '.aim', '<f4')
    assert len(r) == len(y)
    cut = len(r) // 20 * 19
    ok = ~np.isnan(y)
    part = lambda a, b: (r[a:b][ok[a:b]], y[a:b][ok[a:b]])
    return part(0, cut), part(cut, len(r))


sets = [load(f) for f in logs]
train = [np.concatenate([s[0][i] for s in sets]) for i in (0, 1)]
test = [np.concatenate([s[1][i] for s in sets]) for i in (0, 1)]
del sets
tensors = lambda r, y: (torch.from_numpy(r['cap'].astype(np.int64)), torch.from_numpy(r['hand'].copy()),
                        torch.from_numpy(r['bag'].copy()), torch.from_numpy(r['holes'].astype(np.int32)), torch.from_numpy(y))
train, test = tensors(*train), tensors(*test)
n = len(train[0])
SWAP = torch.tensor([0, 1, 2, 4, 3, 6, 5])  # I O T S Z J L in a mirror
BITS = 60 + 44 + 7 + 7


def features(cap, hand, bag, holes, flip):
    """60 cells bottom up, four next holes by column (11th for unseen), Hold, unseen bag."""
    hand, bag, holes = hand.long(), bag.long(), holes.long()
    x = torch.zeros(len(cap), BITS)
    cells = cap[:, None] >> torch.arange(60) & 1
    c = holes[:, None] >> torch.arange(0, 16, 4) & 15
    b = bag[:, None] >> torch.arange(7) & 1
    if flip:
        cells = cells.view(-1, 6, 10).flip(2).reshape(-1, 60)
        c = torch.where(c < 10, 9 - c, c)
        hand, b = SWAP[hand], b[:, SWAP]
    x[:, :60] = cells.float()
    x.scatter_(1, 60 + torch.arange(4) * 11 + c.clamp(max=10), 1.)
    x.scatter_(1, 104 + hand[:, None], 1.)
    x[:, 111:] = b.float()
    return x


class Plain(nn.Module):
    """Dense layers. The first is clipped to [0, 1], as in chess networks."""
    def __init__(self, w):
        super().__init__()
        self.first = nn.Linear(BITS, w[0])
        self.rest = nn.ModuleList(nn.Linear(a, b) for a, b in zip(w, w[1:] + [1]))
        nn.init.zeros_(self.rest[-1].weight)

    def forward(self, x):
        x = self.first(x).clamp(0, 1)
        for i, l in enumerate(self.rest):
            x = l(x if i == 0 else torch.relu(x))
        return x[:, 0]


class Cross(Plain):
    """Every cell and Hold also has a vector for each of the first two holes; every cell one for Hold."""
    def __init__(self, w):
        super().__init__(w)
        self.pairs = nn.Parameter(torch.randn(3, 11, 67, w[0]) * .02)

    def forward(self, x):
        y = self.first(x)
        cells = torch.cat([x[:, :60], x[:, 104:111]], 1)
        for i, sel in enumerate((x[:, 60:71], x[:, 71:82], nn.functional.pad(x[:, 104:111], (0, 4)))):
            who = sel.argmax(1)
            for k in range(11):
                m = (who == k).nonzero()[:, 0]
                if len(m):
                    y = y.index_add(0, m, cells[m] @ self.pairs[i, k])
        x = y.clamp(0, 1)
        for i, l in enumerate(self.rest):
            x = l(x if i == 0 else torch.relu(x))
        return x[:, 0]


class Res(nn.Module):
    """A deep dense network, only to see how much can be learned at all."""
    def __init__(self, w):
        super().__init__()
        self.first = nn.Linear(BITS, w[0])
        self.blocks = nn.ModuleList(nn.Sequential(nn.LayerNorm(w[0]), nn.Linear(w[0], w[1]), nn.GELU(), nn.Linear(w[1], w[0])) for _ in range(w[2]))
        self.last = nn.Sequential(nn.LayerNorm(w[0]), nn.Linear(w[0], 1))
        nn.init.zeros_(self.last[1].weight)

    def forward(self, x):
        x = self.first(x)
        for b in self.blocks:
            x = x + b(x)
        return self.last(x)[:, 0]


net = {'plain': Plain, 'cross': Cross, 'res': Res}[mode](arch)
if get('FROM', ''):
    raw = open(os.environ['FROM'], 'rb').read()
    sizes = [BITS] + arch + [1]
    assert raw[:4] == b'DENS' and list(np.frombuffer(raw, '<u4', len(sizes) + 1, 4)) == [len(arch) + 1] + sizes
    w = np.frombuffer(raw, '<f4', offset=8 + 4 * len(sizes))
    with torch.no_grad():
        for l, a, b in zip([net.first, *net.rest], sizes, sizes[1:]):
            l.weight.copy_(torch.from_numpy(w[:a * b].reshape(a, b).T.copy()))
            l.bias.copy_(torch.from_numpy(w[a * b:a * b + b].copy()))
            w = w[a * b + b:]
    assert not len(w)
opt = torch.optim.AdamW(net.parameters(), lr=rate, weight_decay=0.)
ema = {k: v.clone() for k, v in net.state_dict().items()}


def held(limit=1 << 21):
    keep = {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(ema)
    err, m = np.zeros(2), min(limit, len(test[0]))
    step = max(1, len(test[0]) // m)
    with torch.no_grad():
        for i in range(0, m, 16384):
            at = torch.arange(i, min(i + 16384, m)) * step
            *b, y = (t[at] for t in test)
            p = net(features(*b, False))
            q = (p + net(features(*b, True))) / 2
            err += [((p - y) ** 2).sum().item(), ((q - y) ** 2).sum().item()]
    net.load_state_dict(keep)
    return err / m


base = test[4].var().item()
print(f'{n} boards, {sum(p.numel() for p in net.parameters())} weights, mode {mode} {arch}, mirror {mirror}, target variance held out {base:.5f}', flush=True)
start, seen, mark, step, loss = time.time(), 0, 1, 0, 0.
while True:
    t = (time.time() - start) / 60 / minutes
    if t >= 1:
        break
    for g in opt.param_groups:  # warm up, then a cosine down to a hundredth
        g['lr'] = rate * min(1, (step + 1) / 1000) * (.01 + .99 * (1 + np.cos(np.pi * t)) / 2)
    at = torch.randint(n, (batch,))
    *b, y = (v[at] for v in train)
    e = net(features(*b, bool(mirror) and step % 2 == 1)) - y
    l = (e * e).mean()
    opt.zero_grad(set_to_none=True)
    l.backward()
    opt.step()
    with torch.no_grad():
        k = min(.999, step / (step + 10))
        for a, p in ema.items():
            p.lerp_(net.state_dict()[a], 1 - k)
    loss += (l.item() - loss) * .001 if step else l.item()
    step += 1
    seen += batch
    if t > mark / 12:
        mark += 1
        a, b = held()
        print(f'{60 * minutes * t:.0f}s, {seen / 1e6:.0f}M boards, {seen / n:.2f} passes, training {loss:.5f}, held out {a:.5f}, with mirror {b:.5f}', flush=True)
a, b = held(1 << 23)
print(f'end: {seen / 1e6:.0f}M boards, {seen / n:.2f} passes, held out {a:.5f}, with mirror {b:.5f}, of {base:.5f}')
if mode == 'plain':
    # Little-endian: 'DENS', number of layers, their widths; then per layer the weights input by
    # input, and the biases.
    layers = [('first', BITS)] + [(f'rest.{i}', w) for i, w in enumerate(arch)]
    with open(out, 'wb') as f:
        f.write(b'DENS' + np.array([len(layers), BITS] + arch + [1], '<u4').tobytes())
        for name, _ in layers:
            f.write(ema[name + '.weight'].numpy().T.astype('<f4').tobytes() + ema[name + '.bias'].numpy().astype('<f4').tobytes())
else:
    torch.save({'mode': mode, 'arch': arch, 'state': ema}, out)

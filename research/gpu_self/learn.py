"""learn.py OUT [NAME=VALUE ..]     A player that starts from random numbers and learns the cheese race by playing against itself only, all of it on one accelerator.
It prices what is public after a lock: every cell, Hold, Next-5, the garbage holes on the screen and the rest of the bag. V = rows still to be dug, later rows counting a little less (each lock 1 - c, c from near to far), minus the
usual value, so that a lost game is worth -pace / c. It picks the lock with the best (row dug + V). TD(lambda) towards the player's own later prices. Nothing about good play is given: no features, no search, no other player.
hide: this share of the lessons does not show the last pieces and garbage rows, as if they had not come yet. So it can also price the end of a plan, and then
beam > 0: before each lock it thinks the known pieces through, keeping the best `beam` boards, `depth` locks far, and learns from what it found (its own prices again, nothing else).
origin: begin with the network of an earlier run of this program instead of random numbers."""
import sys, time, json, os, functools
import numpy as np, jax, jax.numpy as jnp
from jax import lax
import cheese as C
S = dict(games=512, steps=32, places=80, wide=256, mid=128, lam=0.8, lr=1e-3, low=1e-4, locks=3e6, batch=4096, passes=1, near=0.1, far=0.02, ramp=0.3, noise=0.0, seed=1, every=20, rounds=3, hide=0.5, beam=0, depth=6, minutes=1e9, origin='')
jax.config.update('jax_default_matmul_precision', 'tensorfloat32')             # enough for prices, twice as fast where the card can do it
OUT = sys.argv[1]
for a in sys.argv[2:]: k, v = a.split('='); S[k] = v if k == 'origin' else type(S[k])(float(v))
P = type('P', (), S)
MIRROR = jnp.array([0, 1, 2, 4, 3, 6, 5])
def start(key):
    k = jax.random.split(key, 12); g = lambda i, *d: jax.random.normal(k[i], d)
    return dict(cell=g(0, C.H * 10, P.wide) * 0.1, hole=g(1, 9, 11, P.wide) * 0.2, rows=g(2, 10, P.wide) * 0.2, hand=g(3, 7, P.wide) * 0.3, queue=g(4, 5, 8, P.wide) * 0.3, bag=g(5, 7, P.wide) * 0.1, b0=jnp.zeros(P.wide),
                w1=g(6, P.wide, P.mid) / P.wide ** .5, b1=jnp.zeros(P.mid), w2=g(7, P.mid, P.mid) / P.mid ** .5 * .5, b2=jnp.zeros(P.mid), w3=jnp.zeros(P.mid), b3=jnp.zeros(()))
def bits(a, n, like): return (a[..., None] >> jnp.arange(n) & 1).astype(like.dtype)
def public(w, k):                                                             # first layer, the part that does not depend on where the piece went
    return w['hand'][k['hand']] + w['b0'] + bits(k['bag'], 7, w['bag']) @ w['bag'] + sum(w['hole'][i][k['holes'][..., i]] for i in range(9)) + sum(w['queue'][i][k['queue'][..., i]] for i in range(5))
def rest(w, x): x = jax.nn.relu(x); x = jax.nn.relu(x @ w['w1'] + w['b1']); x = x + jax.nn.relu(x @ w['w2'] + w['b2']); return x @ w['w3'] + w['b3']
def cells(w, board, rows): b = board[..., 1:C.H + 1]; return bits(b, 10, w['cell']).reshape(b.shape[:-1] + (C.H * 10,)) @ w['cell'] + w['rows'][rows]
def price(w, k): return rest(w, public(w, k) + cells(w, k['board'], k['rows']))
def prices(w, s, m):
    """price of every choice. What is public is the same for all of them but for the four ways to dig or not and to press Hold or not."""
    n = s['hand'].shape[0]; four = dict(board=jnp.zeros((n, 4, 1), jnp.int32), dig=jnp.broadcast_to(jnp.array([0, 0, 1, 1]), (n, 4)), swap=jnp.broadcast_to(jnp.array([0, 1, 0, 1]), (n, 4)), lines=jnp.zeros((n, 4), jnp.int32))
    x = public(w, C.known(s, four)); x = jnp.take_along_axis(x, (m['dig'] * 2 + m['swap'])[..., None], 1); return rest(w, x + cells(w, m['board'], C.refill(s['rows'][:, None], m['lines'], m['dig'])))
def flip(k):
    b = k['board']; m = sum((b >> i & 1) << (9 - i) for i in range(10)); bag = sum((k['bag'] >> i & 1) << MIRROR[i] for i in range(7))
    return dict(board=m, holes=jnp.where(k['holes'] < 10, 9 - k['holes'], 10), rows=k['rows'], hand=MIRROR[k['hand']], queue=jnp.append(MIRROR, 7)[k['queue']], bag=bag)
def cover(k, j, m):
    """The same moment with the last j pieces of Next and the last m garbage rows not known yet: pieces go back into the bag, rows lose their hole."""
    bag, q = k['bag'], k['queue']
    for i in range(4, -1, -1):
        out = i >= 5 - j; back = bag | 1 << jnp.minimum(q[:, i], 6); bag = jnp.where(out, jnp.where(back == 127, 0, back), bag); q = q.at[:, i].set(jnp.where(out, 7, q[:, i]))
    return dict(k, queue=q, bag=bag, holes=jnp.where(jnp.arange(9) < ((k['holes'] < 10).sum(-1) - m)[:, None], k['holes'], 10))
def conceal(key, k):
    a, b, c = jax.random.split(key, 3); n = k['hand'].shape; j = jnp.where(jax.random.uniform(a, n) < P.hide, jax.random.randint(b, n, 1, 6), 0); return cover(k, j, jnp.floor(jax.random.uniform(c, n) * (j + 1)).astype(jnp.int32))
def ahead(k):
    """The next decision as far as it is known now: no new piece, no new garbage rows (a row whose hole is not known cannot be dug)."""
    h = k['holes'][:, 0]; row = jnp.where(h < 10, C.FULL ^ (1 << jnp.minimum(h, 9)), 2047); return dict(board=k['board'].at[:, 0].set(row), holes=jnp.where(k['holes'] < 10, k['holes'], 10), rows=k['rows'], hand=k['hand'], queue=jnp.concatenate([k['queue'], jnp.full_like(k['queue'][:, :1], 7)], 1), bag=k['bag'])
def pick(a, i): return jnp.take_along_axis(a, i.reshape(i.shape + (1,) * (a.ndim - 2)), 1)
def think(w, s, g, c):
    """The best plan over the known pieces: its first lock (a place in C.choices) and its worth."""
    n = s['hand'].shape[0]; B = P.beam; BAD = -1e6
    def grade(s, m, had, far): v = prices(w, s, m).astype(jnp.float32); gain = had[:, None] + (1 - c) ** far * (m['dig'] - g); return gain, jnp.where(m['real'], jnp.where(m['dead'], BAD, gain + (1 - c) ** (far + 1) * v), 2 * BAD)
    m, _ = C.choices(s, P.places, P.rounds); gain, v = grade(s, m, jnp.zeros(n), 0); first = jnp.broadcast_to(jnp.arange(P.places), v.shape); k = m; top = None
    for d in range(P.depth):
        if d:
            z = ahead(jax.tree.map(lambda a: a.reshape((n * B,) + a.shape[2:]), k)); m, _ = C.choices(z, P.places, P.rounds); gain, v = grade(z, m, had.reshape(-1), d); v = jnp.where(lost.reshape(-1)[:, None], 2 * BAD, v)
            gain, v = gain.reshape(n, -1), v.reshape(n, -1); first = jnp.repeat(root, P.places, 1); mm = jax.tree.map(lambda a: a.reshape((n, B * P.places) + a.shape[2:]), m); parent = jnp.broadcast_to(jnp.repeat(jnp.arange(B), P.places), v.shape)
        else: mm = m; parent = jnp.zeros_like(first); z = s
        if d == P.depth - 1: i = jnp.argmax(v, 1)[:, None]; return pick(first, i)[:, 0], pick(v, i)[:, 0]
        t, i = lax.top_k(v, min(3 * B, v.shape[1])); q = jax.tree.map(lambda a: pick(a, i), mm); par = pick(parent, i); wide = (lambda a: a.reshape((n, -1) + a.shape[1:])[jnp.arange(n)[:, None], par])
        full = C.known({x: wide(y).reshape((-1,) + y.shape[1:]) for x, y in z.items()}, jax.tree.map(lambda a: a.reshape((-1, 1) + a.shape[2:]), q)); full = jax.tree.map(lambda a: a.reshape((n, -1) + a.shape[2:]), full)
        code = (full['board'] * jnp.asarray(np.random.default_rng(7).integers(1, 2 ** 31 - 1, C.R), jnp.int32)).sum(-1) ^ (full['hand'] * 40503 + full['rows'] * 7919 + (full['holes'] * jnp.asarray(11 ** np.arange(9) % 2 ** 31, jnp.int32)).sum(-1))
        twin = ((code[:, :, None] == code[:, None, :]) & (jnp.arange(code.shape[1])[None, None, :] < jnp.arange(code.shape[1])[None, :, None])).any(-1); _, j = lax.top_k(jnp.where(twin, 1.5 * BAD, t), B)
        k = jax.tree.map(lambda a: pick(a, j), full); i = pick(i, j); root = pick(first, i); had = pick(gain, i); lost = pick(t, j) <= BAD
def step(w, s, key, g, c):
    a, b, z = jax.random.split(key, 3); m, cut = C.choices(s, P.places, P.rounds)
    if P.beam: i, worth = think(w, s, g, c); worth = jnp.maximum(worth, -g / c)
    else:
        v = prices(w, s, m).astype(jnp.float32); score = jnp.where(m['dead'], -g / c, m['dig'] - g + (1 - c) * v); score = jnp.where(m['real'], score, -1e9)
        if P.noise: score = score + P.noise * jax.random.gumbel(z, score.shape)
        i = jnp.argmax(score, 1); worth = pick(score, i[:, None])[:, 0]
    m = jax.tree.map(lambda x: pick(x, i[:, None])[:, 0], m); k = jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], m))); dead, dig = m['dead'], m['dig']; n = C.reveal(a, k); f = C.fresh(b, dead.shape[0])
    s = jax.tree.map(lambda x, y: jnp.where(dead.reshape((-1,) + (1,) * (x.ndim - 1)), x, y), f, n)
    return s, dict(k=k, worth=worth, v=price(w, k), dig=dig, dead=dead, cut=cut, tops=(k['board'] != 0).sum(-1))
def aims(t, g, c):                                                            # what the price after lock i should have been: worth = what the next decision looked like to it
    def back(z, x):
        worth, dig, dead = x; return jnp.where(dead, -g / c, (1 - P.lam) * worth + P.lam * (dig - g + (1 - c) * z)), z
    return lax.scan(back, t['v'][-1].astype(jnp.float32), (t['worth'], t['dig'], t['dead']), reverse=True)[1]
def loss(w, k, aim, on): return (jnp.square(price(w, k).astype(jnp.float32) - aim) * on).sum() / on.sum()
@functools.partial(jax.jit, donate_argnums=(0, 1, 2))
def turn(w, o, s, g, c, n, key, rate):
    a, b = jax.random.split(key); s, t = lax.scan(lambda s, k: step(w, s, k, g, c), s, jax.random.split(a, P.steps)); aim = aims(t, g, c)
    flat = jax.tree.map(lambda x: x[:-1].reshape((-1,) + x.shape[2:]), t['k']); y = aim[:-1].reshape(-1); on = (~t['dead'][:-1]).reshape(-1).astype(jnp.float32); m = y.shape[0] // P.batch
    def learn(z, i):
        w, o, n = z; i, side = i; k = jax.tree.map(lambda x: x[i], flat); k = jax.tree.map(lambda p, q: jnp.where(side, p, q), flip(k), k); k = conceal(jax.random.fold_in(b, n), k) if P.hide else k; l, d = jax.value_and_grad(loss)(w, k, y[i], on[i]); n = n + 1
        o = jax.tree.map(lambda o, d: (0.9 * o[0] + 0.1 * d, 0.999 * o[1] + 0.001 * d * d), o, d, is_leaf=lambda x: isinstance(x, tuple))
        w = jax.tree.map(lambda w, o: w - rate * (o[0] / (1 - 0.9 ** n)) / (jnp.sqrt(o[1] / (1 - 0.999 ** n)) + 1e-8), w, o, is_leaf=lambda x: isinstance(x, tuple)); return (w, o, n), l
    at = jnp.concatenate([jax.random.permutation(k, y.shape[0])[:m * P.batch].reshape(m, P.batch) for k in jax.random.split(b, P.passes)])
    (w, o, n), l = lax.scan(learn, (w, o, n), (at, jax.random.bernoulli(b, shape=(at.shape[0],))))
    dug = t['dig'].mean(); ok = on.sum(); return w, o, s, n, dict(loss=l.mean(), dug=dug, dead=t['dead'].mean(), cut=t['cut'].mean(), spread=jnp.std(y), high=t['tops'].mean())
def wider(x): return jnp.pad(x, ((0, 0), (0, 8 - x.shape[1]), (0, 0)))          # networks from before there was an entry for 'piece not known yet'
def net(n):                                                                    # a file, or the name of a finished job next to this checkout (worker.py)
    z = np.load(n if os.path.exists(n) else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../runs/research/gpu_self/runs', n + '.npz')); w = {k[2:]: jnp.asarray(z[k]) for k in z if k.startswith('w.')}; return dict(w, queue=wider(w['queue'])), json.loads(str(z['rest']))
def save(f, w, o, s, rest): np.savez(f + '.part.npz', **{'w.' + k: np.asarray(v) for k, v in w.items()}, **{'m.' + k: np.asarray(v[0]) for k, v in o.items()}, **{'q.' + k: np.asarray(v[1]) for k, v in o.items()}, rest=json.dumps(rest)); os.replace(f + '.part.npz', f + '.npz')
def main():
    key = jax.random.key(int(P.seed)); w = start(key); o = {k: (jnp.zeros_like(v), jnp.zeros_like(v)) for k, v in w.items()}; g, n, done, i, spent = 0.05, 0, 0, 0, 0.0
    if P.origin: w, rest = net(P.origin); g = rest['g']
    if os.path.exists(OUT + '.npz'):
        z = np.load(OUT + '.npz'); rest = json.loads(str(z['rest'])); w = {k: jnp.asarray(z['w.' + k]) for k in w}; o = {k: (jnp.asarray(z['m.' + k]), jnp.asarray(z['q.' + k])) for k in w}; g, n, done, i, spent = (rest[x] for x in ('g', 'n', 'done', 'i', 'spent')); w['queue'] = wider(w['queue']); o['queue'] = tuple(map(wider, o['queue']))
    s = C.fresh(jax.random.fold_in(key, 7 + i), P.games); n = jnp.float32(n); log = open(OUT + '.log', 'a'); t0 = lap = time.time(); sums = []; print(json.dumps(S), jax.devices(), file=log, flush=True); saved = time.time()
    while done < P.locks and time.time() - t0 < 60 * P.minutes:
        c = P.near * (P.far / P.near) ** min(1, done / (P.ramp * P.locks)); rate = P.low + (P.lr - P.low) * 0.5 * (1 + np.cos(np.pi * min(1, done / P.locks))); w, o, s, n, r = turn(w, o, s, jnp.float32(g), jnp.float32(c), n, jax.random.fold_in(key, 1000 + i), jnp.float32(rate)); i += 1; done += P.games * P.steps
        sums.append(r)
        if i % P.every == 0:
            m = {k: float(np.mean([float(x[k]) for x in sums])) for k in r}; sums = []; g += 0.3 * (m['dug'] - g) if i > P.every or P.origin else m['dug'] - g
            line = f"{done / 1e6:.2f}M locks, {spent + time.time() - t0:.0f} s, {P.games * P.steps * P.every / (time.time() - lap) / 1e3:.1f}k a second, per 100 rows {100 / max(m['dug'], 1e-3):.1f}, lost per 1000 locks {1000 * m['dead']:.2f}, loss {m['loss']:.4f}, spread {m['spread']:.3f}, height {m['high']:.2f}, left out {m['cut']:.4f}"
            lap = time.time(); print(line, file=log, flush=True); print(line, flush=True)
            if time.time() - saved > 120: save(OUT, w, o, s, dict(g=g, n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=S)); saved = time.time()
    save(OUT, w, o, s, dict(g=g, n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=S))
if __name__ == '__main__': main()

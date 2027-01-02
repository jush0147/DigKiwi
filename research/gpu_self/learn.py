"""learn.py OUT [NAME=VALUE ..]     A player that starts from random numbers and learns the cheese race by playing against itself only, all of it on one accelerator.
It prices what is public after a lock: every cell, Hold, Next-5, the garbage holes on the screen and the rest of the bag. V = rows still to be dug, later rows counting a little less (each lock 1 - c, c from near to far), minus the
usual value, so that a lost game is worth -pace / c. It picks the lock with the best (row dug + V). TD(lambda) towards the player's own later prices. Nothing about good play is given: no features, no search, no other player.
hide: this share of the lessons does not show the last pieces and garbage rows, as if they had not come yet. So it can also price the end of a plan, and then
beam > 0: before each lock it thinks the known pieces through, keeping the best `beam` boards, `depth` locks far, and learns from what it found (its own prices again, nothing else).
race: rows in a race; it sees how many are left, and the race ends with the last one. 0: endless.
stray: this share of the locks is drawn at random around the best one (heat), to see other boards too.
pure: nothing but the goal, the fewest pieces to finish a race. No row counts less for being far away (c = 0), and a lost game is simply begun again: what was dug is gone, the pieces stay used (v0: the worth of a new race).
      With c = 0 the point for a dug row changes no decision: every finished race has the same number of them. mixed: new games are of any length up to race. mirror=0: it is not told that left and right are alike. tall=17: the real field of 20 rows, garbage included, in place of at most 10 rows of stack.
origin: begin with the network of an earlier run of this program instead of random numbers. go=1: go on with that run exactly where it stopped (same settings).
pack: price only the real places, at most so many for each decision on average (much faster with a big network; the same prices).
half: the places are priced with half the digits, as rough as a card likes it. What is learned keeps all of them.
locks: the whole plan. stop: end here for now, for an exam on the way."""
import sys, time, json, os, functools
import numpy as np, jax, jax.numpy as jnp
from jax import lax
os.environ.setdefault('TALL', next((a[5:] for a in sys.argv if a.startswith('tall=')), '10'))
import cheese as C
S = dict(games=512, steps=32, places=80, wide=256, mid=128, lam=0.8, lr=1e-3, low=1e-4, locks=3e6, batch=4096, passes=1, near=0.1, far=0.02, ramp=0.3, seed=1, every=20, rounds=3, hide=0.5, beam=0, depth=6, deal=0, race=0, stray=0.0, heat=0.3, pure=0, mixed=0, mirror=1, tall=10, rate=0.0, rare=0, table=0, whole=0, slack=12.0, soon=32, pack=0, half=0, minutes=1e9, stop=1e18, go=0, origin='')
jax.config.update('jax_default_matmul_precision', 'tensorfloat32')             # enough for prices, twice as fast where the card can do it
OUT = sys.argv[1]
for a in sys.argv[2:]: k, v = a.split('='); S[k] = v if k == 'origin' else type(S[k])(float(v))
P = type('P', (), S)
MIRROR = jnp.array([0, 1, 2, 4, 3, 6, 5])
SOON = P.soon                                                                  # rows still to be dug: every number below this has its own entry, the last one means 'many'
def start(key):
    k = jax.random.split(key, 12); g = lambda i, *d: jax.random.normal(k[i], d)
    return dict(cell=g(0, C.H * 10, P.wide) * 0.1, hole=g(1, 9, 11, P.wide) * 0.2, rows=g(2, 10, P.wide) * 0.2, hand=g(3, 7, P.wide) * 0.3, queue=g(4, 5, 8, P.wide) * 0.3, bag=g(5, 7, P.wide) * 0.1, b0=jnp.zeros(P.wide),
                w1=g(6, P.wide, P.mid) / P.wide ** .5, b1=jnp.zeros(P.mid), w2=g(7, P.mid, P.mid) / P.mid ** .5 * .5, b2=jnp.zeros(P.mid), w3=jnp.zeros(P.mid), b3=jnp.zeros(()), left=jnp.zeros((P.race + 1 if P.pure else SOON, P.wide)))
def bits(a, n, like): return (a[..., None] >> jnp.arange(n) & 1).astype(like.dtype)
def public(w, k):                                                             # first layer, the part that does not depend on where the piece went
    return w['hand'][k['hand']] + w['b0'] + bits(k['bag'], 7, w['bag']) @ w['bag'] + sum(w['hole'][i][k['holes'][..., i]] for i in range(9)) + sum(w['queue'][i][jnp.minimum(k['queue'][..., i], 7)] for i in range(5))
def rest(w, x): x = jax.nn.relu(x); x = jax.nn.relu(x @ w['w1'] + w['b1']); x = x + jax.nn.relu(x @ w['w2'] + w['b2']); return x.astype(jnp.float32) @ w['w3'].astype(jnp.float32) + w['b3'].astype(jnp.float32)
def cells(w, board, rows, left): b = board[..., 1:C.H + 1]; return bits(b, 10, w['cell']).reshape(b.shape[:-1] + (C.H * 10,)) @ w['cell'] + w['rows'][rows] + w['left'][jnp.clip(left, 0, w['left'].shape[0] - 1)]
def price(w, k): return rest(w, public(w, k) + cells(w, k['board'], k['rows'], k['left']))
def prices(w, s, m):
    return prices_(jax.tree.map(lambda x: x.astype(jnp.float16), w) if P.half else w, s, m)
def prices_(w, s, m):
    """price of every choice, nothing for a finished race. What is public is the same for all of them but for the four ways to dig or not and to press Hold or not."""
    n = s['hand'].shape[0]; four = dict(board=jnp.zeros((n, 4, 1), jnp.int32), dig=jnp.broadcast_to(jnp.array([0, 0, 1, 1]), (n, 4)), swap=jnp.broadcast_to(jnp.array([0, 1, 0, 1]), (n, 4)), lines=jnp.zeros((n, 4), jnp.int32))
    x = public(w, C.known(s, four)); left = s['left'][:, None] - m['dig']
    if P.pack:                                                                # a decision has about 46 places, and room for twice as many: only the real ones are priced. If there were more than pack for each on average, the rest would not be played (crowd counts them)
        K = m['dig'].shape[1]; at = jnp.nonzero(m['real'].reshape(-1), size=min(n * P.pack, n * K), fill_value=n * K)[0]; i = jnp.minimum(at, n * K - 1); r = i // K; f = lambda a: a.reshape((n * K,) + a.shape[2:])[i]; l = f(left)
        v = rest(w, x[r, f(m['dig']) * 2 + f(m['swap'])] + cells(w, f(m['board']), C.refill(s['rows'][r], f(m['lines']), f(m['dig']), s['left'][r] - f(m['dig'])), l)); return jnp.full(n * K + 1, -1e5, jnp.float32).at[at].set(jnp.where(l == 0, 0, v).astype(jnp.float32))[:n * K].reshape(n, K)
    x = jnp.take_along_axis(x, (m['dig'] * 2 + m['swap'])[..., None], 1)
    return jnp.where(left == 0, 0, rest(w, x + cells(w, m['board'], C.refill(s['rows'][:, None], m['lines'], m['dig'], left), left)))
def flip(k):
    b = k['board']; m = sum((b >> i & 1) << (9 - i) for i in range(10)); bag = sum((k['bag'] >> i & 1) << MIRROR[i] for i in range(7))
    return dict(board=m, holes=jnp.where(k['holes'] < 10, 9 - k['holes'], 10), rows=k['rows'], left=k['left'], hand=MIRROR[k['hand']], queue=jnp.append(MIRROR, jnp.array([7, 8]))[k['queue']], bag=bag)
def cover(k, j, m):
    """The same moment with the last j pieces of Next and the last m garbage rows not known yet: pieces go back into the bag, rows lose their hole."""
    bag, q = k['bag'], k['queue']
    for i in range(4, -1, -1):
        out = (i >= 5 - j) & (q[:, i] < 7); back = bag | 1 << jnp.minimum(q[:, i], 6); bag = jnp.where(out, jnp.where(back == 127, 0, back), bag); q = q.at[:, i].set(jnp.where(out, 7, q[:, i]))
    return dict(k, queue=q, bag=bag, holes=jnp.where(jnp.arange(9) < ((k['holes'] < 10).sum(-1) - m)[:, None], k['holes'], 10))
def conceal(key, k):
    a, b, c = jax.random.split(key, 3); n = k['hand'].shape; j = jnp.where(jax.random.uniform(a, n) < P.hide, jax.random.randint(b, n, 1, 6), 0); return cover(k, j, jnp.floor(jax.random.uniform(c, n) * (j + 1)).astype(jnp.int32))
def ahead(k):
    """The next decision as far as it is known now: no new piece, no new garbage rows (a row whose hole is not known cannot be dug)."""
    h = k['holes'][:, 0]; row = jnp.where(h < 10, C.FULL ^ (1 << jnp.minimum(h, 9)), 2047); return dict(board=k['board'].at[:, 0].set(row), holes=jnp.where(k['holes'] < 10, k['holes'], 10), rows=k['rows'], left=k['left'], hand=k['hand'], queue=jnp.concatenate([k['queue'], jnp.full_like(k['queue'][:, :1], 7)], 1), bag=k['bag'])
def pick(a, i): return jnp.take_along_axis(a, i.reshape(i.shape + (1,) * (a.ndim - 2)), 1)
CODE = np.random.default_rng(7).integers(1, 2 ** 31 - 1, C.R + 9)
def lost_worth(left, g, c, v0): return left - P.race + v0 - g if P.pure else jnp.full(left.shape, -g / c)      # of the lock that loses a game with so many rows left
def think(w, s, g, c, v0=0.0):
    """The best plan over the known pieces: its first lock (a place in C.choices) and its worth. A plan that ends the race is complete.
    deal: the best so many plans are judged one lock further, over every piece that may come next, each answered as well as possible."""
    n = s['hand'].shape[0]; BAD = -1e6; top = jnp.full(n, 3 * BAD); best = jnp.zeros(n, jnp.int32)
    def grade(z, m, had, far):                                                # rows less locks up to and with this lock, worth of the plan, and is the race over
        v = prices(w, z, m).astype(jnp.float32); gain = had[:, None] + (1 - c) ** far * (m['dig'] - g); return gain, jnp.where(m['real'], jnp.where(m['dead'], BAD, gain + (1 - c) ** (far + 1) * v), 3 * BAD), m['real'] & ~m['dead'] & ((z['left'][:, None] == m['dig']) | C.blind(z, m))
    def keep(z, m, v, K):                                                     # the K best different boards, in full
        t, i = lax.top_k(v, min(3 * K, v.shape[1])); par = i // P.places; q = jax.tree.map(lambda a: pick(a, i).reshape((-1, 1) + a.shape[2:]), m); z = {x: y.reshape((n, -1) + y.shape[1:])[jnp.arange(n)[:, None], par].reshape((-1,) + y.shape[1:]) for x, y in z.items()}
        full = jax.tree.map(lambda a: a.reshape((n, -1) + a.shape[2:]), C.known(z, q)); code = (jnp.concatenate([full['board'], full['holes']], -1) * jnp.asarray(CODE, jnp.int32)).sum(-1) ^ (full['hand'] * 40503 + full['rows'] * 7919)
        twin = ((code[:, :, None] == code[:, None, :]) & (jnp.arange(code.shape[1])[None, None, :] < jnp.arange(code.shape[1])[None, :, None])).any(-1); t, j = lax.top_k(jnp.where(twin, 2 * BAD, t), K); return jax.tree.map(lambda a: pick(a, j), full), pick(i, j), t
    z, had, root, lost = s, jnp.zeros(n), None, None; far = jnp.zeros(n, bool); near = best, top
    for d in range(P.depth):
        far = z['queue'].reshape(n, -1)[:, 0] > 6                            # Hold is empty and the piece of this lock is not known: the best plan up to here counts
        m, _ = C.choices(z, P.places, P.rounds); gain, v, over = grade(z, m, had, d); v = v if lost is None else jnp.where(lost[:, None], 3 * BAD, v); over = over & (v > BAD)
        gain, v, over = (x.reshape(n, -1) for x in (gain, v, over)); first = jnp.broadcast_to(jnp.arange(P.places), v.shape) if root is None else jnp.repeat(root, P.places, 1); m = jax.tree.map(lambda a: a.reshape((n, -1) + a.shape[2:]), m)
        e = jnp.where(over, v, 3 * BAD); i = jnp.argmax(e, 1)[:, None]; e = pick(e, i)[:, 0]; best = jnp.where(e > top, pick(first, i)[:, 0], best); top = jnp.maximum(top, e); v = jnp.where(over, 3 * BAD, v)
        if d == P.depth - 1 and not P.deal: i = jnp.argmax(v, 1)[:, None]; e = jnp.where(far, near[1], pick(v, i)[:, 0]); return jnp.where(e > top, jnp.where(far, near[0], pick(first, i)[:, 0]), best), jnp.maximum(e, top)
        k, i, t = keep(z, m, v, P.beam if d < P.depth - 1 else P.deal); root = pick(first, i); near = (root[:, 0], t[:, 0]) if d < P.depth - 1 else near; had = pick(gain, i).reshape(-1); lost = (t <= BAD).reshape(-1); z = ahead(jax.tree.map(lambda a: a.reshape((-1,) + a.shape[2:]), k))
    bag = jnp.where(z['bag'] == 0, 127, z['bag']); total = 0
    for p in range(7):
        y = dict(z, queue=z['queue'].at[:, 0].set(p), bag=bag & ~(1 << p)); m, _ = C.choices(y, P.places, P.rounds); _, v, _ = grade(y, m, had, P.depth); total = total + (bag >> p & 1) * jnp.maximum(v.max(1), had + (1 - c) ** P.depth * lost_worth(z['left'], g, c, v0))
    v = jnp.where(lost, 3 * BAD, total / bits(bag, 7, total).sum(-1)).reshape(n, -1); i = jnp.argmax(v, 1)[:, None]; e = jnp.where(far, near[1], pick(v, i)[:, 0]); return jnp.where(e > top, jnp.where(far, near[0], pick(root, i)[:, 0]), best), jnp.maximum(e, top)
def step(w, s, key, g, c, v0=0.0):
    a, b, z = jax.random.split(key, 3); m, cut = C.choices(s, P.places, P.rounds)
    off = jnp.zeros(cut.shape, bool); m_all = m['real'].sum(1)
    if P.beam: i, worth = think(w, s, g, c, v0); worth = jnp.maximum(worth, lost_worth(s['left'], g, c, v0))
    else:
        v = prices(w, s, m).astype(jnp.float32); fall = lost_worth(s['left'], g, c, v0); score = jnp.where(m['dead'], fall[:, None], m['dig'] - g + (1 - c) * v); score = jnp.where(m['real'], score, -1e9)
        i = jnp.argmax(score, 1); worth = pick(score, i[:, None])[:, 0]
        if P.stray: y, z = jax.random.split(z); off = jax.random.uniform(y, off.shape) < P.stray; i = jnp.where(off, jnp.argmax(score + P.heat * jax.random.gumbel(z, score.shape), 1), i)
    m = jax.tree.map(lambda x: pick(x, i[:, None])[:, 0], m); k = jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], m))); dead, dig = m['dead'], m['dig']; done = (k['left'] == 0) & ~dead; n = C.reveal(a, k); b, y = jax.random.split(b); f = C.fresh(b, dead.shape[0], jax.random.randint(y, dead.shape, 1, P.race + 1) if P.mixed else P.race or C.ENDLESS); k = k if P.race else dict(k, left=k['left'] * 0 + C.ENDLESS)
    s = jax.tree.map(lambda x, y: jnp.where((dead | done).reshape((-1,) + (1,) * (x.ndim - 1)), x, y), f, n)
    fall = lost_worth(k['left'] + dig, g, c, v0); return s, dict(k=k, worth=worth, fall=fall, v=price(w, k), dig=dig, dead=dead, done=done, off=off, cut=cut, crowd=m_all, tops=(k['board'] != 0).sum(-1))
def begin(w, key, g):                                                         # what a new race is worth before its first lock
    s = C.fresh(key, 1024, P.race); m, _ = C.choices(s, P.places, P.rounds); return jnp.where(m['real'] & ~m['dead'], m['dig'] - g + prices(w, s, m).astype(jnp.float32), -1e9).max(1).mean()
def aims(t, g, c):                                                            # what the price after lock i should have been: worth = what the next decision looked like to it. Nothing flows back over a lock it did not think best (off)
    def back(z, x):
        worth, dig, dead, done, off, fall = x; real = jnp.where(dead, fall, (1 - P.lam) * worth + P.lam * (dig - g + (1 - c) * jnp.where(done, 0, z))); return jnp.where(off, worth, real), z
    return lax.scan(back, t['v'][-1].astype(jnp.float32), tuple(t[x] for x in ('worth', 'dig', 'dead', 'done', 'off', 'fall')), reverse=True)[1]
def loss(w, k, aim, on): return (jnp.square(price(w, k).astype(jnp.float32) - aim) * on).sum() / on.sum()
@functools.partial(jax.jit, donate_argnums=(0, 1, 2))
def turn(w, o, s, g, c, n, key, rate):
    a, b = jax.random.split(key); v0 = begin(w, jax.random.fold_in(key, 9), g) if P.pure else 0.0; s, t = lax.scan(lambda s, k: step(w, s, k, g, c, v0), s, jax.random.split(a, P.steps)); aim = aims(t, g, c)
    flat = jax.tree.map(lambda x: x[:-1].reshape((-1,) + x.shape[2:]), t['k']); y = aim[:-1].reshape(-1); on = (~(t['dead'] | t['done'])[:-1]).reshape(-1).astype(jnp.float32); m = y.shape[0] // P.batch
    def learn(z, i):
        w, o, n = z; i, side = i; k = jax.tree.map(lambda x: x[i], flat); k = jax.tree.map(lambda p, q: jnp.where(side, p, q), flip(k), k); k = conceal(jax.random.fold_in(b, n), k) if P.hide else k; l, d = jax.value_and_grad(loss)(w, k, y[i], on[i]); n = n + 1
        o = jax.tree.map(lambda o, d: (0.9 * o[0] + 0.1 * d, 0.999 * o[1] + 0.001 * d * d), o, d, is_leaf=lambda x: isinstance(x, tuple))
        w = jax.tree.map(lambda w, o: w - rate * (o[0] / (1 - 0.9 ** n)) / (jnp.sqrt(o[1] / (1 - 0.999 ** n)) + 1e-8), w, o, is_leaf=lambda x: isinstance(x, tuple)); return (w, o, n), l
    at = jnp.concatenate([jax.random.permutation(k, y.shape[0])[:m * P.batch].reshape(m, P.batch) for k in jax.random.split(b, P.passes)])
    (w, o, n), l = lax.scan(learn, (w, o, n), (at, jax.random.bernoulli(b, 0.5 if P.mirror else 0.0, (at.shape[0],))))
    dug = t['dig'].mean(); ok = on.sum(); return w, o, s, n, dict(loss=l.mean(), dug=dug, dead=t['dead'].mean(), done=t['done'].mean(), v0=jnp.float32(v0), cut=t['cut'].mean(), crowd=t['crowd'].sum(1).max() / P.games, spread=jnp.std(y), high=t['tops'].mean())
def many(x): n = P.race + 1 if P.pure else 0; return jnp.concatenate([x, jnp.repeat(x[-1:], max(0, n - x.shape[0]), 0)])      # the goal without discount needs an entry for every number of rows left
def whole(w): return dict(w, queue=jnp.pad(w['queue'], ((0, 0), (0, 8 - w['queue'].shape[1]), (0, 0))), left=many(w.get('left', jnp.zeros((SOON, w['cell'].shape[1])))))      # networks from before 'piece not known yet' and 'rows still to be dug'
def net(n):                                                                    # a file, or the name of a finished job next to this checkout (worker.py)
    z = np.load(n if os.path.exists(n) else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../runs/research/gpu_self/runs', n + '.npz')); w = {k[2:]: jnp.asarray(z[k]) for k in z if k.startswith('w.')}; return whole(w), json.loads(str(z['rest']))
def its(r):                                                                    # the discount a saved network was playing with when it was saved. Exams must use this one, not the setting of the exam (Neon, #440)
    S, far = r['S'], lambda S: S['near'] * (S['far'] / S['near']) ** min(1, r['done'] / (S.get('ramp', 0.3) * S['locks'])); assert bool(S.get('pure')) == bool(P.pure), 'pure=1 belongs to this network, or not'; return 0.0 if P.pure else far(S)
def found():                                                                   # the file to go on from: this run's own, or with go=1 the one of origin
    f = OUT + '.npz'; return f if os.path.exists(f) else (P.origin if os.path.exists(P.origin) else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../runs/research/gpu_self/runs', P.origin + '.npz')) if P.go else ''
def save(f, w, o, s, rest): np.savez(f + '.part.npz', **{'w.' + k: np.asarray(v) for k, v in w.items()}, **{'m.' + k: np.asarray(v[0]) for k, v in o.items()}, **{'q.' + k: np.asarray(v[1]) for k, v in o.items()}, rest=json.dumps(rest)); os.replace(f + '.part.npz', f + '.npz')
BUSY = []
def watch():                                                                   # how busy the card is, asked every five seconds while a run goes on
    import subprocess, threading
    def go():
        while True:
            try: BUSY.append([float(x) for x in subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,power.draw', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5).stdout.split('\n')[0].split(',')])
            except Exception: return
            time.sleep(5)
    threading.Thread(target=go, daemon=True).start()
def busy(): a = np.array(BUSY or [[np.nan, np.nan]]).mean(0); BUSY.clear(); return f"card busy {a[0]:.0f}%, {a[1]:.0f} W"
def main():
    watch()
    key = jax.random.key(int(P.seed)); w = start(key); o = {k: (jnp.zeros_like(v), jnp.zeros_like(v)) for k, v in w.items()}; g, n, done, i, spent = 0.05, 0, 0, 0, 0.0
    if P.origin: w, rest = net(P.origin); g = rest['g']
    if found():
        z = np.load(found()); rest = json.loads(str(z['rest'])); w, p, q = (whole({k[2:]: jnp.asarray(z[k]) for k in z if k.startswith(x)}) for x in ('w.', 'm.', 'q.')); o = {k: (p[k], q[k]) for k in w}; g, n, done, i, spent = (rest[x] for x in ('g', 'n', 'done', 'i', 'spent'))
    s = C.fresh(jax.random.fold_in(key, 7 + i), P.games, jax.random.randint(jax.random.fold_in(key, 8 + i), (P.games,), 1, P.race + 1) if P.race else C.ENDLESS); n = jnp.float32(n); log = open(OUT + '.log', 'a'); t0 = lap = time.time(); sums = []; print(json.dumps(S), jax.devices(), file=log, flush=True); saved = time.time()
    while done < min(P.locks, P.stop) and time.time() - t0 < 60 * P.minutes:
        c = 0.0 if P.pure else P.near * (P.far / P.near) ** min(1, done / (P.ramp * P.locks)); rate = P.low + (P.lr - P.low) * 0.5 * (1 + np.cos(np.pi * min(1, done / P.locks))); w, o, s, n, r = turn(w, o, s, jnp.float32(g), jnp.float32(c), n, jax.random.fold_in(key, 1000 + i), jnp.float32(rate)); i += 1; done += P.games * P.steps
        sums.append(r)
        if i % P.every == 0:
            m = {k: float(np.mean([float(x[k]) for x in sums])) for k in r}; sums = []; g += 0.3 * (m['dug'] - g) if i > P.every or P.origin else m['dug'] - g
            line = f"{done / 1e6:.2f}M locks, {spent + time.time() - t0:.0f} s, {P.games * P.steps * P.every / (time.time() - lap) / 1e3:.1f}k a second, per 100 rows {100 / max(m['dug'], 1e-3):.1f}, lost per 1000 locks {1000 * m['dead']:.2f}, races done {100 * m['done'] / max(m['done'] + m['dead'], 1e-9):.1f}%, a new race is worth {m['v0']:.2f}, loss {m['loss']:.4f}, spread {m['spread']:.3f}, height {m['high']:.2f}, left out {m['cut']:.4f}, places {m['crowd']:.1f}, {busy()}"
            lap = time.time(); print(line, file=log, flush=True); print(line, flush=True)
            if time.time() - saved > 120: save(OUT, w, o, s, dict(g=g, n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=S)); saved = time.time()
    save(OUT, w, o, s, dict(g=g, n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=S))
if __name__ == '__main__': main()

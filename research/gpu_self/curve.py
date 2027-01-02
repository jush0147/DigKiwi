"""curve.py OUT [NAME=VALUE ..]     As win.py with rare=1: from random numbers, scored by winning or losing only, against its own past results. But every lock teaches it all KINDS targets at once, not only the one it is playing for:
a race done in 62 pieces has won against 62 and more and lost against 61 and less. So it learns the whole curve 'chance to be done within b pieces', each b with its own best lock: for a target b the lock that is best for b counts,
whatever was played, and what really happened later counts only as long as the locks played were the best ones for b too. The board is read once; the target only enters at the end, as a question put to what was read.
table=1: points by difficulty instead of one target a game. A race that is done within line k gets as many points as games it usually takes to do so once (1 / SHARE: 1.2 points for the usual ones, 215 for what it does
once in 215 games), and every lock is played for the most points to be expected. The table is made of its own results, for every number of rows, and moves with them. Its chances are then those of this one way of playing.
whole=1: once it has got as far as whole races, it plays nothing but those. Their lines start from the pace of its shorter races and move by the share won, not by the number of games.
mirror=1, hide: half of the lessons are seen in a mirror, and in this share of them the last pieces are not shown, as in learn.py."""
import os, time, json, functools
import numpy as np, jax, jax.numpy as jnp
from jax import lax
import learn as M, cheese as C
P = M.P; OUT = M.OUT; pick = M.pick; MOST = 500; KINDS = 16; SHARE = 0.5 ** ((KINDS - 0.5 - jnp.arange(KINDS)) / 2); POINTS = 1 / SHARE - jnp.append(1 / SHARE, 0)[1:]
def clock(left, p): left, p = jnp.broadcast_arrays(left, p); a, b = left.astype(jnp.float32), p.astype(jnp.float32); s = b - a; return jnp.stack([a / 50, b / 100, s / 50, jnp.log1p(a), jnp.log1p(jnp.maximum(s, 0)), s / (a + 3), jnp.sqrt(a) / 5, s / jnp.sqrt(a + 1) / 5], -1)
def start(key): w = M.start(key); g = lambda i, *d: jax.random.normal(jax.random.fold_in(key, 77 + i), d); return dict(w, ask1=g(0, 8, 64) * 0.5, ask2=g(1, 64) * 0.5, ask3=g(2, 64, P.mid) * 0.02, ask4=jnp.zeros(8))
def read(w, x): x = jax.nn.relu(x); x = jax.nn.relu(x @ w['w1'] + w['b1']); return x + jax.nn.relu(x @ w['w2'] + w['b2'])
def ask(w, left, b): c = clock(left, b); return jax.nn.relu(c @ w['ask1'] + w['ask2']) @ w['ask3'] + w['w3'], c @ w['ask4'] + w['b3']       # what to ask for a target, and how easy it is as such
def chance(w, k, b):
    """log odds to be done within b more pieces, after a lock. b: one for every position, or several (last axis)"""
    one = b.ndim == k['left'].ndim; b = b[..., None] if one else b; h = read(w, M.public(w, k) + M.cells(w, k['board'], k['rows'], k['left'])); u, e = ask(w, k['left'][..., None], b); v = (u @ h[..., None])[..., 0] + e; return v[..., 0] if one else v
def chances(w, s, m, b):
    """The same for every choice (positions, choices, targets). Won and lost games are known."""
    one = b.ndim == 1; b = b[:, None] if one else b; n = s['hand'].shape[0]; four = dict(board=jnp.zeros((n, 4, 1), jnp.int32), dig=jnp.broadcast_to(jnp.array([0, 0, 1, 1]), (n, 4)), swap=jnp.broadcast_to(jnp.array([0, 1, 0, 1]), (n, 4)), lines=jnp.zeros((n, 4), jnp.int32))
    x = jnp.take_along_axis(M.public(w, C.known(s, four)), (m['dig'] * 2 + m['swap'])[..., None], 1); left = s['left'][:, None] - m['dig']; h = read(w, x + M.cells(w, m['board'], C.refill(s['rows'][:, None], m['lines'], m['dig'], left), left))
    def side(d): u, e = ask(w, s['left'][:, None] - d, b - 1); return h @ u.swapaxes(1, 2) + e[:, None]
    v = jnp.where(m['dig'][..., None] > 0, side(1), side(0)).astype(jnp.float32); out = m['dead'][..., None] | (left[..., None] > b[:, None] - 1); won = jnp.broadcast_to((left == 0)[..., None], v.shape)
    v = jnp.where(m['real'][..., None], jnp.where(out, -40, jnp.where(won, 40, jnp.clip(v, -30, 30))), -99); return (v[..., 0], out[..., 0], won[..., 0]) if one else (v, out, won)
def points(v, D):
    """Points to be expected from every choice. D: the lines, less any number. Lines that stand at the fewest pieces possible (equal to the first) count as the easiest one of them."""
    keep = jnp.concatenate([D[:, 1:] != D[:, :1], jnp.ones_like(D[:, :1], bool)], 1); return jnp.where(v[..., 0] > -90, (jax.nn.sigmoid(v) * (POINTS * keep)[:, None]).sum(-1), -1)
def think(w, s, b, table):
    """The first lock of the best plan over the known pieces, as learn.py thinks, judged by the chance to be done in time (b: one target a position) or by the points (table: all lines). Keeps the best P.beam boards, P.depth locks far."""
    b = b[:, None] if b.ndim == 1 else b; n = b.shape[0]; BAD = -1e6; K = P.beam; top = jnp.full(n, 3 * BAD); best = jnp.zeros(n, jnp.int32); z, root, lost = s, None, None; near = best, top
    for d in range(P.depth):
        far = z['queue'].reshape(n, -1)[:, 0] > 6                            # Hold is empty and the piece of this lock is not known: the best plan up to here counts
        m, _ = C.choices(z, P.places, P.rounds); y = jnp.repeat(b, z['hand'].shape[0] // n, 0) - d; v, out, won = chances(w, z, m, y); over = (won.any(-1) | C.blind(z, m)) & m['real'] & ~m['dead'] & ~out.all(-1)
        v = jnp.where(m['real'], jnp.where(out.all(-1), BAD, points(v, y) if table else v[..., 0]), 3 * BAD); v = v if lost is None else jnp.where(lost[:, None], 3 * BAD, v); over = over & (v > BAD); v, over = v.reshape(n, -1), over.reshape(n, -1)
        first = jnp.broadcast_to(jnp.arange(P.places), v.shape) if root is None else jnp.repeat(root, P.places, 1); m = jax.tree.map(lambda a: a.reshape((n, -1) + a.shape[2:]), m)
        e = jnp.where(over, v, 3 * BAD); i = jnp.argmax(e, 1)[:, None]; e = pick(e, i)[:, 0]; best = jnp.where(e > top, pick(first, i)[:, 0], best); top = jnp.maximum(top, e); v = jnp.where(over, 3 * BAD, v)
        if d == P.depth - 1: i = jnp.argmax(v, 1)[:, None]; e = jnp.where(far, near[1], pick(v, i)[:, 0]); return jnp.where(e > top, jnp.where(far, near[0], pick(first, i)[:, 0]), best)
        t, i = lax.top_k(v, min(3 * K, v.shape[1])); par = i // P.places; q = jax.tree.map(lambda a: pick(a, i).reshape((-1, 1) + a.shape[2:]), m); z = {x: a.reshape((n, -1) + a.shape[1:])[jnp.arange(n)[:, None], par].reshape((-1,) + a.shape[1:]) for x, a in z.items()}
        full = jax.tree.map(lambda a: a.reshape((n, -1) + a.shape[2:]), C.known(z, q)); code = (jnp.concatenate([full['board'], full['holes']], -1) * jnp.asarray(M.CODE, jnp.int32)).sum(-1) ^ (full['hand'] * 40503 + full['rows'] * 7919)
        twin = ((code[:, :, None] == code[:, None, :]) & (jnp.arange(code.shape[1])[None, None, :] < jnp.arange(code.shape[1])[None, :, None])).any(-1); t, j = lax.top_k(jnp.where(twin, 2 * BAD, t), K); i = pick(i, j); root = pick(first, i); near = root[:, 0], t[:, 0]; lost = (t <= BAD).reshape(-1); z = M.ahead(jax.tree.map(lambda a: pick(a, j).reshape((-1,) + a.shape[2:]), full))
def deal(key, n, T, top):
    """New games: rows, the pieces given, and how many more or fewer each of the other targets would give."""
    a, b, c, d = jax.random.split(key, 4); j = jnp.full(n, KINDS - 1) if P.table else jax.random.randint(d, (n,), 0, KINDS); L = jax.random.randint(a, (n,), 1, top + 1); L = jnp.where(top == P.race, P.race, L) if P.whole else L; G = jnp.maximum(L[:, None], jnp.floor(T[L] + jax.random.uniform(c, (n, 1))).astype(jnp.int32)); g = pick(G, j[:, None])[:, 0]
    return C.fresh(b, n, L), g, L * KINDS + j, jnp.where(L == P.race, jnp.clip(g, 0, MOST - 1), 0), G - g[:, None]
def step(w, z, key, T, top):
    s, p, L, B, D = z; a, b = jax.random.split(key); m, cut = C.choices(s, P.places, P.rounds); v, out, won = chances(w, s, m, p[:, None] + D); j = (L % KINDS)[:, None]; i = jnp.argmax(points(v, D) if P.table else jnp.take_along_axis(v, j[:, None], 2)[..., 0], 1)[:, None]
    best = pick(v, i)[:, 0] if P.table else v.max(1); v, out, won = (pick(x, i)[:, 0] for x in (v, out, won)); won = won & ~out; m = jax.tree.map(lambda x: pick(x, i)[:, 0], m); k = jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], m))); n = C.reveal(a, k); q = p - 1; f = deal(b, p.shape[0], T, top)
    mine = lambda x: jnp.take_along_axis(x, j, 1)[:, 0]; lost, mywon = mine(out), mine(won); end = lost | mywon; g = jax.tree.map(lambda x, y: jnp.where(end.reshape((-1,) + (1,) * (x.ndim - 1)), x, y), f, (n, q, L, B, D))
    return g, dict(k=k, b=q[:, None] + D, worth=jax.nn.sigmoid(best), v=jax.nn.sigmoid(v), same=v >= best - 1e-4, won=won, out=out, end=end, mywon=mywon, dead=m['dead'], dig=m['dig'], L=L, B=B, cut=cut, tops=(k['board'] != 0).sum(-1))
def aims(t):
    """What the chance after lock i should have been, for every target: what the next decision looked like, and as far as the lock played was the best one for this target, what came after it."""
    def back(z, x): worth, v, same, won, out, end = x; real = jnp.where(won, 1.0, jnp.where(out, 0.0, jnp.where(end[:, None], v, z))); return (1 - P.lam) * worth + P.lam * jnp.where(same, real, worth), z
    return lax.scan(back, t['v'][-1], tuple(t[x] for x in ('worth', 'v', 'same', 'won', 'out', 'end')), reverse=True)[1]
def loss(w, k, b, aim, on): v = chance(w, k, b).astype(jnp.float32); return ((jax.nn.softplus(v) - aim * v) * on).sum() / jnp.maximum(on.sum(), 1)
@functools.partial(jax.jit, donate_argnums=(0, 1))
def turn(w, o, z, T, top, tally, n, key, rate):
    a, b, c = jax.random.split(key, 3); z, t = lax.scan(lambda z, k: step(w, z, k, T, top), z, jax.random.split(a, P.steps)); aim = aims(t); end = t['end']
    flat = jax.tree.map(lambda x: x[:-1].reshape((-1,) + x.shape[2:]), dict(k=t['k'], b=t['b'])); y = aim[:-1].reshape(-1, KINDS); on = (~end[:-1].reshape(-1)[:, None] & (flat['k']['left'][:, None] <= flat['b'])).astype(jnp.float32); m = y.shape[0] // P.batch
    if P.mirror: h = jax.random.bernoulli(c, 0.5, (y.shape[0],)); flat['k'] = jax.tree.map(lambda x, f: jnp.where(h.reshape((-1,) + (1,) * (x.ndim - 1)), f, x), flat['k'], {x: v.astype(flat['k'][x].dtype) for x, v in M.flip(flat['k']).items()} | {x: flat['k'][x] for x in flat['k'] if x not in M.flip(flat['k'])})
    def learn(z, i):
        w, o, n = z; k = jax.tree.map(lambda x: x[i], flat); k['k'] = M.conceal(jax.random.fold_in(c, n.astype(jnp.int32)), k['k']) if P.hide else k['k']; l, d = jax.value_and_grad(loss)(w, k['k'], k['b'], y[i], on[i]); n = n + 1
        o = jax.tree.map(lambda o, d: (0.9 * o[0] + 0.1 * d, 0.999 * o[1] + 0.001 * d * d), o, d, is_leaf=lambda x: isinstance(x, tuple))
        w = jax.tree.map(lambda w, o: w - rate * (o[0] / (1 - 0.9 ** n)) / (jnp.sqrt(o[1] / (1 - 0.999 ** n)) + 1e-8), w, o, is_leaf=lambda x: isinstance(x, tuple)); return (w, o, n), l
    at = jnp.concatenate([jax.random.permutation(k, y.shape[0])[:m * P.batch].reshape(m, P.batch) for k in jax.random.split(b, P.passes)]); (w, o, n), l = lax.scan(learn, (w, o, n), at)
    add = lambda x: jnp.zeros((P.race + 1) * KINDS).at[t['L'].reshape(-1)].add(x.reshape(-1).astype(jnp.float32)).reshape(P.race + 1, KINDS); each = lambda x: jnp.zeros((P.race + 1, KINDS)).at[(t['L'] // KINDS).reshape(-1)].add(x.reshape(-1, KINDS).astype(jnp.float32)); games, wins = (each(jnp.broadcast_to(end[..., None], t['won'].shape)), each(t['won'])) if P.table else (add(end), add(t['mywon'])); r = jnp.arange(P.race + 1)[:, None]
    most = r * P.slack + 10; go = (0.002 if P.table else 0.01) * (SHARE * games - wins)
    if P.whole: go = jnp.where(r == P.race, jnp.clip(0.0005 * (SHARE * games - wins) / jnp.maximum(games, 1) / (SHARE * (1 - SHARE)), -0.003, 0.003), go)         # many whole races end at once, long after their line was set: a step by the number of games would swing for ever (lines.py)
    T = jnp.clip(T * jnp.exp(go), r, most); tally = tally + jnp.stack([games[top].sum(), wins[top].sum()]); full = tally[0] >= 100; up = full & (tally[1] >= 0.9 * SHARE.mean() * tally[0]) & (top < P.race); tally = jnp.where(full, 0, tally)
    T = jnp.where(up & (r == top + 1), jnp.minimum(most, T[top] * (top + 1) / top + 3), T); seen = lambda x: jnp.zeros(MOST).at[t['B'].reshape(-1)].add(x.reshape(-1).astype(jnp.float32)).at[0].set(0)
    if P.whole: x = jnp.arange(P.race // 2, P.race); T = T.at[P.race].set(jnp.where(up & (top == P.race - 1), jnp.maximum(lax.cummax((T[x] * P.race / x[:, None]).min(0)), P.race), T[P.race]))         # the first lines for whole races: the best pace of its races half as long and longer
    return w, o, z, T, top + up, tally, n, dict(full=seen(end), fwon=seen(t['mywon']), loss=l.mean(), games=games, wins=wins, dead=t['dead'].mean(), dug=t['dig'].mean(), cut=t['cut'].mean(), high=t['tops'].mean(), same=(t['same'] * (t['b'] >= t['k']['left'][..., None])).sum() / (t['b'] >= t['k']['left'][..., None]).sum())
def main():
    key = jax.random.key(int(P.seed)); w = start(key); o = {k: (jnp.zeros_like(v), jnp.zeros_like(v)) for k, v in w.items()}; T = jnp.repeat((jnp.arange(P.race + 1) * P.slack + 10)[:, None], KINDS, 1); top = jnp.int32(1); tally = jnp.zeros(2); n, done, i, spent = 0, 0, 0, 0.0; full = np.zeros((2, MOST))
    if M.found():
        f = np.load(M.found()); rest = json.loads(str(f['rest'])); w, p, q = ({k[2:]: jnp.asarray(f[k]) for k in f if k.startswith(x)} for x in ('w.', 'm.', 'q.')); o = {k: (p[k], q[k]) for k in w}; T = jnp.array(rest['T']); top = jnp.int32(rest['top']); n, done, i, spent = (rest[x] for x in ('n', 'done', 'i', 'spent')); full = np.array(rest['full'])
    z = deal(jax.random.fold_in(key, 7 + i), P.games, T, top); n = jnp.float32(n); log = open(OUT + '.log', 'a'); t0 = lap = saved = time.time(); sums = []; print(json.dumps(M.S), jax.devices(), file=log, flush=True)
    pack = lambda: dict(full=full.tolist(), top=int(top), T=np.asarray(T).tolist(), n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=M.S, g=0.5)
    while done < min(P.locks, P.stop) and time.time() - t0 < 60 * P.minutes:
        rate = P.low + (P.lr - P.low) * 0.5 * (1 + np.cos(np.pi * min(1, done / P.locks))); w, o, z, T, top, tally, n, r = turn(w, o, z, T, top, tally, n, jax.random.fold_in(key, 1000 + i), jnp.float32(rate)); i += 1; done += P.games * P.steps; sums.append(r)
        if i % P.every == 0:
            m = {k: np.mean([np.asarray(x[k]) for x in sums], 0) for k in r}; now = np.stack([m['full'], m['fwon']]) * len(sums); full = full + now; few = lambda h, q: int(np.searchsorted(np.cumsum(h), q * h.sum())) if h.sum() else 0; sums = []; t = np.asarray(T); G, W = m['games'], m['wins']; part = lambda a, b: f"{100 * W[a:b].sum() / max(G[a:b].sum(), 1e-9):.0f}%"
            line = f"{done / 1e6:.2f}M locks, {spent + time.time() - t0:.0f} s, {P.games * P.steps * P.every / (time.time() - lap) / 1e3:.1f}k a second, up to {int(top)} rows, pieces beaten in 3 games of 10 for 1 5 20 50 100 rows {' '.join(f'{t[x, 12]:.1f}' if x <= int(top) else '-' for x in (1, 5, 20, 50, 100) if x <= P.race)}, for the longest {t[min(int(top), P.race), 12]:.1f} and the rarest {t[min(int(top), P.race), 0]:.1f}, whole races {int(now[0].sum())}, points a game {(W.sum(0) * np.asarray(POINTS)).sum() / max(G.sum() / KINDS, 1e-9) if P.table else 0:.2f}, fewest won with {few(now[1], 1e-9)} (ever {few(full[1], 1e-9)}), won of 1-5 {part(1, 6)} 6-30 {part(6, 31)} 31- {part(31, P.race + 1)}, per 100 rows {100 / max(m['dug'], 1e-3):.1f}, lost per 1000 locks {1000 * m['dead']:.2f}, loss {m['loss']:.4f}, height {m['high']:.2f}, left out {m['cut']:.4f}, best for the other targets too {m['same']:.3f}"
            lap = time.time(); print(line, file=log, flush=True); print(line, flush=True)
            if time.time() - saved > 120: M.save(OUT, w, o, None, pack()); saved = time.time()
    M.save(OUT, w, o, None, pack())
if __name__ == '__main__': main()

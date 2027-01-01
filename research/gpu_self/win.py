"""win.py OUT [NAME=VALUE ..]     A player that starts from random numbers and only ever learns whether it won. Settings as in learn.py.
A game: so many rows (1 to top, any number equally often) and so many pieces. top starts at 1 and grows by one whenever it wins nearly its share of 100 of its longest games, up to race. All rows dug with the pieces given: won. Lost on the board, or out of pieces: lost. Nothing else is ever scored, nothing is discounted.
Its opponent is its own past: a game is given as many pieces as a past game of its own took for these rows; as many or fewer wins. The past is kept as KINDS results for every number of rows, from its
best to its worst; each shrinks when it wins against it and grows when it loses, so that against the j-th of them it wins (j + 1/2) / KINDS of the games, which is what a past self drawn at random would give.
rare=1: the past results are drawn by how rare they are, not evenly: the 16 are beaten in 84% of the games, 59%, 42%, 30% .. down to 0.5% (each 0.71 times the one before), so rare results are played for as often as usual ones.
rate > 0: one opponent instead, the one it beats with this share. slack: pieces a row at the very beginning.
It sees the board, the pieces, the garbage, the rows still to dig and the pieces left, and prices them by the chance to win. TD(lambda) towards its own later chances."""
import os, sys, time, json, functools
import numpy as np, jax, jax.numpy as jnp
from jax import lax
import learn as M, cheese as C
P = M.P; OUT = M.OUT; pick = M.pick
def clock(left, p): left, p = jnp.broadcast_arrays(left, p); a, b = left.astype(jnp.float32), p.astype(jnp.float32); s = b - a; return jnp.stack([a / 50, b / 100, s / 50, jnp.log1p(a), jnp.log1p(jnp.maximum(s, 0)), s / (a + 3), jnp.sqrt(a) / 5, s / jnp.sqrt(a + 1) / 5], -1)
def start(key): w = M.start(key); return dict(w, clock=jax.random.normal(jax.random.fold_in(key, 77), (8, P.wide)) * 0.3)
def chance(w, k, p): return M.rest(w, M.public(w, k) + M.cells(w, k['board'], k['rows'], k['left']) + clock(k['left'], p) @ w['clock'])       # log odds to win, after a lock, p pieces left
def chances(w, s, m, p):
    """The same for every choice. Won and lost games are known."""
    n = s['hand'].shape[0]; four = dict(board=jnp.zeros((n, 4, 1), jnp.int32), dig=jnp.broadcast_to(jnp.array([0, 0, 1, 1]), (n, 4)), swap=jnp.broadcast_to(jnp.array([0, 1, 0, 1]), (n, 4)), lines=jnp.zeros((n, 4), jnp.int32))
    left = s['left'][:, None] - jnp.array([0, 0, 1, 1]); x = M.public(w, C.known(s, four)) + clock(left, p[:, None] - 1) @ w['clock']; x = jnp.take_along_axis(x, (m['dig'] * 2 + m['swap'])[..., None], 1); left = s['left'][:, None] - m['dig']
    v = M.rest(w, x + M.cells(w, m['board'], C.refill(s['rows'][:, None], m['lines'], m['dig'], left), left)).astype(jnp.float32); out = m['dead'] | (left > p[:, None] - 1); return jnp.where(m['real'], jnp.where(out, -40, jnp.where(left == 0, 40, jnp.clip(v, -30, 30))), -99), out, left == 0
MOST = 500                                                                    # a whole race: how many were played and won with so many pieces (the last entry: that many or more)
KINDS = 1 if P.rate else 16; SHARE = jnp.array([P.rate]) if P.rate else 0.5 ** ((KINDS - 0.5 - jnp.arange(KINDS)) / 2) if P.rare else (jnp.arange(KINDS) + 0.5) / KINDS
def deal(key, n, T, top, full=False):
    """New games: rows, and the pieces given for them (rounded up or down at random)."""
    a, b, c, d = jax.random.split(key, 4); j = jax.random.randint(d, (n,), 0, KINDS); L = jnp.full(n, P.race) if full else jax.random.randint(a, (n,), 1, top + 1); return C.fresh(b, n, L), jnp.maximum(L, (give := jnp.floor(T[L, j] + jax.random.uniform(c, (n,))).astype(jnp.int32))), L * KINDS + j, jnp.where(L == P.race, jnp.clip(give, 0, MOST - 1), 0)
def step(w, z, key, T, top, full=False):
    s, p, L, B = z; a, b, y = jax.random.split(key, 3); m, cut = C.choices(s, P.places, P.rounds); v, out, won = chances(w, s, m, p); i = jnp.argmax(v, 1)[:, None]; best = pick(v, i)[:, 0]
    m = jax.tree.map(lambda x: pick(x, i)[:, 0], m); out, won = pick(out, i)[:, 0], pick(won, i)[:, 0]; won = won & ~out; k = jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], m))); n = C.reveal(a, k); q = p - 1; f, fp, fl, fb = deal(b, p.shape[0], T, top, full); end = out | won
    g = jax.tree.map(lambda x, y: jnp.where(end.reshape((-1,) + (1,) * (x.ndim - 1)), x, y), (f, fp, fl, fb), (n, q, L, B)); return g, dict(k=k, p=q, worth=jax.nn.sigmoid(best), v=jax.nn.sigmoid(chance(w, k, q).astype(jnp.float32)), won=won, out=out, dead=m['dead'], dig=m['dig'], L=L, B=B, cut=cut, tops=(k['board'] != 0).sum(-1))
def aims(t):
    def back(z, x): worth, won, out = x; return (1 - P.lam) * worth + P.lam * jnp.where(won, 1.0, jnp.where(out, 0.0, z)), z
    return lax.scan(back, t['v'][-1], (t['worth'], t['won'], t['out']), reverse=True)[1]
def loss(w, k, p, aim, on): v = chance(w, k, p).astype(jnp.float32); return ((jax.nn.softplus(v) - aim * v) * on).sum() / jnp.maximum(on.sum(), 1)
@functools.partial(jax.jit, donate_argnums=(0, 1))
def turn(w, o, z, T, top, tally, n, key, rate):
    a, b = jax.random.split(key); z, t = lax.scan(lambda z, k: step(w, z, k, T, top), z, jax.random.split(a, P.steps)); aim = aims(t); end = t['won'] | t['out']
    flat = jax.tree.map(lambda x: x[:-1].reshape((-1,) + x.shape[2:]), dict(k=t['k'], p=t['p'])); y = aim[:-1].reshape(-1); on = (~end[:-1]).reshape(-1).astype(jnp.float32); m = y.shape[0] // P.batch
    def learn(z, i):
        w, o, n = z; k = jax.tree.map(lambda x: x[i], flat); l, d = jax.value_and_grad(loss)(w, k['k'], k['p'], y[i], on[i]); n = n + 1
        o = jax.tree.map(lambda o, d: (0.9 * o[0] + 0.1 * d, 0.999 * o[1] + 0.001 * d * d), o, d, is_leaf=lambda x: isinstance(x, tuple))
        w = jax.tree.map(lambda w, o: w - rate * (o[0] / (1 - 0.9 ** n)) / (jnp.sqrt(o[1] / (1 - 0.999 ** n)) + 1e-8), w, o, is_leaf=lambda x: isinstance(x, tuple)); return (w, o, n), l
    at = jnp.concatenate([jax.random.permutation(k, y.shape[0])[:m * P.batch].reshape(m, P.batch) for k in jax.random.split(b, P.passes)]); (w, o, n), l = lax.scan(learn, (w, o, n), at)
    add = lambda x: jnp.zeros((P.race + 1) * KINDS).at[t['L'].reshape(-1)].add(x.reshape(-1).astype(jnp.float32)).reshape(P.race + 1, KINDS); games, wins = add(end), add(t['won']); r = jnp.arange(P.race + 1)[:, None]
    most = r * P.slack + 10; T = jnp.clip(T * jnp.exp(0.01 * (SHARE * games - wins)), r, most); tally = tally + jnp.stack([games[top].sum(), wins[top].sum()]); full = tally[0] >= 100; up = full & (tally[1] >= 0.9 * SHARE.mean() * tally[0]) & (top < P.race); tally = jnp.where(full, 0, tally)
    T = jnp.where(up & (r == top + 1), jnp.minimum(most, T[top] * (top + 1) / top + 3), T); seen = lambda x: jnp.zeros(MOST).at[t['B'].reshape(-1)].add(x.reshape(-1).astype(jnp.float32)).at[0].set(0); return w, o, z, T, top + up, tally, n, dict(full=seen(end), fwon=seen(t['won']), loss=l.mean(), games=games, wins=wins, dead=t['dead'].mean(), dug=t['dig'].mean(), cut=t['cut'].mean(), high=t['tops'].mean())
def main():
    key = jax.random.key(int(P.seed)); w = start(key); o = {k: (jnp.zeros_like(v), jnp.zeros_like(v)) for k, v in w.items()}; T = jnp.repeat((jnp.arange(P.race + 1) * P.slack + 10)[:, None], KINDS, 1); top = jnp.int32(1); tally = jnp.zeros(2); n, done, i, spent = 0, 0, 0, 0.0
    if os.path.exists(OUT + '.npz'):
        f = np.load(OUT + '.npz'); rest = json.loads(str(f['rest'])); w, p, q = ({k[2:]: jnp.asarray(f[k]) for k in f if k.startswith(x)} for x in ('w.', 'm.', 'q.')); o = {k: (p[k], q[k]) for k in w}; T = jnp.array(rest['T']); top = jnp.int32(rest['top']); n, done, i, spent = (rest[x] for x in ('n', 'done', 'i', 'spent'))
    z = deal(jax.random.fold_in(key, 7 + i), P.games, T, top); n = jnp.float32(n); log = open(OUT + '.log', 'a'); t0 = lap = saved = time.time(); sums = []; full = np.array(rest['full']) if spent and 'full' in rest else np.zeros((2, MOST)); print(json.dumps(M.S), jax.devices(), file=log, flush=True)
    pack = lambda: dict(full=full.tolist(), top=int(top), T=np.asarray(T).tolist(), n=float(n), done=done, i=i, spent=spent + time.time() - t0, S=M.S, g=0.5)
    while done < P.locks and time.time() - t0 < 60 * P.minutes:
        rate = P.low + (P.lr - P.low) * 0.5 * (1 + np.cos(np.pi * min(1, done / P.locks))); w, o, z, T, top, tally, n, r = turn(w, o, z, T, top, tally, n, jax.random.fold_in(key, 1000 + i), jnp.float32(rate)); i += 1; done += P.games * P.steps; sums.append(r)
        if i % P.every == 0:
            m = {k: np.mean([np.asarray(x[k]) for x in sums], 0) for k in r}; now = np.stack([m['full'], m['fwon']]) * len(sums); full = full + now; few = lambda h, q: int(np.searchsorted(np.cumsum(h), q * h.sum())) if h.sum() else 0; sums = []; t = np.asarray(T)[:, KINDS // 2]; best = np.asarray(T)[min(int(top), P.race), 0]; G, W = m['games'], m['wins']; part = lambda a, b: f"{100 * W[a:b].sum() / max(G[a:b].sum(), 1e-9):.0f}%"
            line = f"{done / 1e6:.2f}M locks, {spent + time.time() - t0:.0f} s, {P.games * P.steps * P.every / (time.time() - lap) / 1e3:.1f}k a second, up to {int(top)} rows, pieces given by the middle one for 1 5 20 50 100 rows {' '.join(f'{t[x]:.1f}' if x <= int(top) else '-' for x in (1, 5, 20, 50, 100))}, by the best for the longest {best:.1f}, whole races {int(now[0].sum())} given at least {few(now[0], 1e-9)} a tenth up to {few(now[0], .1)} half up to {few(now[0], .5)} fewest won with {few(now[1], 1e-9)} (ever {few(full[1], 1e-9)}), won of 1-5 {part(1, 6)} 6-30 {part(6, 31)} 31- {part(31, P.race + 1)}, per 100 rows {100 / max(m['dug'], 1e-3):.1f}, lost per 1000 locks {1000 * m['dead']:.2f}, loss {m['loss']:.4f}, height {m['high']:.2f}, left out {m['cut']:.4f}"
            lap = time.time(); print(line, file=log, flush=True); print(line, flush=True)
            if time.time() - saved > 120: M.save(OUT, w, o, None, pack()); saved = time.time()
    M.save(OUT, w, o, None, pack())
if __name__ == '__main__': main()

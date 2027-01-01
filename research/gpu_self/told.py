"""told.py OUT NET tell=220,240,.. [times=K games=N race=100 ..]     Does a player of win.py make use of the pieces it is given? It learns nothing here. K times N whole races for every number of pieces told, each played until it is won, lost, or out of pieces.
Prints how many were done within x pieces, for every x told: the row that was told x should be the best one in the column x. Also, on the way: how often the same position gets another lock when the player is told 20 pieces less,
how often it thinks its chances fall with one piece more (which cannot be), and for a network of learn.py (told nothing) the same columns. beam, depth: it thinks the known pieces through first (networks of curve.py and learn.py)."""
import sys, time; T = [int(x) for a in sys.argv[3:] if a.startswith('tell=') for x in a[5:].split(',')]; K = int(([a[6:] for a in sys.argv[3:] if a.startswith('times=')] or ['1'])[0]); net = sys.argv[2]; sys.argv = ['x', sys.argv[1], *[a for a in sys.argv[3:] if not a.startswith(('tell=', 'times='))]]
import numpy as np, jax, jax.numpy as jnp, win, curve, learn as M, cheese as C
P = M.P; w, r = M.net(net); W = curve if 'ask1' in w else win; table = r['S'].get('table', 0); told = not table and ('clock' in w or 'ask1' in w); lines = jnp.array(r['T'])[P.race] if table else None; key = jax.random.key(int(P.seed) + 99); R = jnp.arange(P.games)
def lock(s, p, key):
    if table:                                                                 # the lines of its table for a whole race, less the pieces used (p: 9999 less those)
        m, _ = C.choices(s, P.places, P.rounds); b = jnp.maximum(P.race, jnp.floor(lines + 0.5)).astype(jnp.int32)[None] + p[:, None] - 9999; v, _, won = curve.chances(w, s, m, b); i = (curve.think(w, s, b, 1) if P.beam else jnp.argmax(curve.points(v, b), 1))[:, None]; a = jax.tree.map(lambda x: M.pick(x, i)[:, 0], m)
        return C.reveal(key, jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], a)))), M.pick(won, i)[:, 0, 0] & ~a['dead'], a['dead'], jnp.zeros((3, P.games))
    if not told: s, o = M.step(w, s, key, r['g'], 0.0 if P.pure else float(P.far), 0.0); return s, o['done'], o['dead'], jnp.zeros((3, P.games))
    m, _ = C.choices(s, P.places, P.rounds); pick = lambda v: jnp.argmax(v, 1)[:, None]; (v, out, won), (u, no, _) = W.chances(w, s, m, p), W.chances(w, s, m, p - 20); i, j = curve.think(w, s, p, 0)[:, None] if P.beam else pick(v), pick(u)
    one = lambda i: jax.tree.map(lambda x: M.pick(x, i)[:, 0], m); a, b = one(i), one(j); both = ~M.pick(no, j)[:, 0] & ~M.pick(out, i)[:, 0]; other = (a['board'] != b['board']).any(-1) | (a['dig'] != b['dig']) | (a['swap'] != b['swap'])
    k = jax.tree.map(lambda x: x[:, 0], C.known(s, jax.tree.map(lambda x: x[:, None], a))); fall = W.chance(w, k, p) < W.chance(w, k, p - 1); return C.reveal(key, k), M.pick(won, i)[:, 0] & ~a['dead'], a['dead'], jnp.stack([both, both & other, both & fall]).astype(jnp.float32)
@jax.jit
def run(key, b, most):
    s = C.fresh(key, P.games, P.race)
    def f(z):
        s, t, on, at, q, h = z; s, won, dead, x = lock(s, jnp.full(P.games, b - t), jax.random.fold_in(key, t)); at = jnp.where(on & won, t + 1, at); return s, t + 1, on & ~won & ~dead, at, q + (x * on).sum(1), h
    return jax.lax.while_loop(lambda z: (z[1] < most) & z[2].any(), f, (s, 0, jnp.ones(P.games, bool), jnp.full(P.games, 9999), jnp.zeros(3), 0))[3:5]
out = open(sys.argv[1] + '.log', 'a')
if table: print('lines of its table', np.round(np.asarray(lines), 1).tolist(), file=out)
for b in T if told else [max(T)]:
    t = time.time(); L = [[np.asarray(x) for x in run(jax.random.fold_in(key, i), b if told else 9999, b if told else int(lines.max()) + 1 if table else 500)] for i in range(K)]; at, q = np.concatenate([x[0] for x in L]), sum(x[1] for x in L); n = len(at); fin = at[at < 9999]
    line = f"{net.split('/')[-1]} race {P.race}{f' thinks {P.beam}x{P.depth}' if P.beam else ''} told {b if told else '-'}: {n} races, done {len(fin) / n:.4f}, mean of those {fin.mean() if len(fin) else 0:.2f}, best {fin.min() if len(fin) else 0}, within " + ' '.join(f"{x}:{(at <= x).mean():.5f}" for x in T if x <= b or not told) + (f", another lock with 20 less {q[1] / max(q[0], 1):.4f}, chances fall with one more {q[2] / max(q[0], 1):.4f}" if told else '') + f", {time.time() - t:.0f} s"
    print(line, flush=True); print(line, file=out, flush=True)

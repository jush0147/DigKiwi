"""half.py OUT NET [settings]: the largest number inside the network on boards it really meets, against the 65,504 that half precision can hold; and how far rough and exact prices are apart."""
import sys; net = sys.argv[2]; sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[3:]
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
P = M.P; w, r = M.net(net); key = jax.random.key(5); s = C.fresh(key, P.games, jax.random.randint(key, (P.games,), 1, P.race + 1)); big = np.zeros(4); f = jax.jit(lambda s, k: M.step(w, s, k, r['g'], M.its(r), 0.0))
def inside(k): x = M.public(w, k) + M.cells(w, k['board'], k['rows'], k['left']); a = jax.nn.relu(x); b = jax.nn.relu(a @ w['w1'] + w['b1']); c = b + jax.nn.relu(b @ w['w2'] + w['b2']); return jnp.stack([jnp.abs(x).max(), b.max(), c.max(), jnp.abs(M.rest(w, x)).max()])
g = jax.jit(inside)
for t in range(60): s, o = f(s, jax.random.fold_in(key, t)); big = np.maximum(big, np.asarray(g(o['k'])))
print(net, 'boards', 60 * P.games, 'largest inside each layer and price', big.round(1), 'of 65504')
m, _ = C.choices(s, P.places, P.rounds); P.half = 0; a = np.asarray(M.prices(w, s, m), np.float64); P.half = 1; b = np.asarray(M.prices(w, s, m), np.float64); ok = np.asarray(m['real'])
print(net, 'largest gap rough against exact', np.abs(a - b)[ok].max().round(4), 'nan', np.isnan(b).sum())

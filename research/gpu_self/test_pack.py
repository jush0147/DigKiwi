"""Pricing only the real places (pack) gives the same prices, the same lock and the same plans as pricing all of them."""
import sys; sys.argv = ['x', '/tmp/none', 'race=100', 'tall=17', 'places=96', 'rounds=0', 'wide=64', 'mid=32']
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
P = M.P; key = jax.random.key(4); w = M.start(key); w['w3'] = jax.random.normal(key, w['w3'].shape) * .3; s = C.fresh(key, 128, 100); g, c = .4, .01; seen = most = 0
def both(f):
    out = []
    for P.pack in (0, 56): out.append(jax.tree.map(np.asarray, jax.jit(f)(s)))
    return out
for t in range(4):
    P.pack, P.beam = 0, 0; go = jax.jit(lambda s, k: M.step(w, s, k, g, c)[0])
    for i in range(12): s = go(s, jax.random.fold_in(key, 100 * t + i))
    (a, m), (b, _) = both(lambda s: (lambda m: (M.prices(w, s, m).astype(jnp.float32), m))(C.choices(s, 96, 0)[0])); real = m['real']; seen += real.sum(); most = max(most, real.sum(1).mean()); assert np.abs(a - b)[real].max() < 1e-5, np.abs(a - b)[real].max()
    P.beam, P.depth = 3, 3; (i, u), (j, v) = both(lambda s: M.think(w, s, g, c)); assert (i == j).all() and np.abs(u - v).max() < 1e-4
print('places', seen, 'the same prices; on average at most', round(float(most), 1), 'a decision; the same plans')

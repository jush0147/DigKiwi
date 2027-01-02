"""fit.py OUT NET [settings]: is the price of a position what it claims to be? Plays each of 12 positions of a race 2,048 times to the end and compares the price with the plain mean and with the bold mean of what came."""
import sys; net = sys.argv[2]; sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[3:]
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
P = M.P; w, r = M.net(net); g, c = r['g'], M.its(r); T = r['S'].get('bold', 0) or 1.35; K = jax.random.key(3); f = jax.jit(lambda s, k: M.step(w, s, k, g, c, 0.0)); R = 2048; rows = []
for q in range(12):
    s = C.fresh(jax.random.fold_in(K, q), 1, P.race)
    for t in range(1 + q): s, o = f(s, jax.random.fold_in(K, 100 * q + t))
    k = jax.tree.map(lambda x: jnp.repeat(x, R, 0), o['k']); s = C.reveal(jax.random.fold_in(K, 9000 + q), k); tot, on = np.zeros(R), np.ones(R, bool)
    for t in range(90):
        s, x = f(s, jax.random.fold_in(K, 10 ** 5 + 1000 * q + t)); tot += on * (1 - c) ** t * np.where(x['dead'], -g / c, np.asarray(x['dig']) - g); on &= ~np.asarray(x['dead'] | x['done'])
        if not on.any(): break
    rows.append((float(o['v'][0]), tot.mean(), np.log(np.exp(T * tot).mean()) / T))
a = np.array(rows); print(net.split('/')[-1]); print('price, plain mean, bold mean'); print(a.round(2)); print('price less plain mean', (a[:, 0] - a[:, 1]).mean().round(3), ' price less bold mean', (a[:, 0] - a[:, 2]).mean().round(3), ' typical size of the second', np.abs(a[:, 0] - a[:, 2]).mean().round(3))

"""Does thinking ahead play by the rules? (1) A plan's next moment is the real next moment with the news covered up. (2) With room for every first lock, two locks deep, it finds the best of all pairs. (3) The same with only one or two garbage rows on the screen and more to come: a plan ends where the next row has not shown yet."""
import sys; RACE = int(sys.argv[1]) if len(sys.argv) > 1 else 100; sys.argv = ['x', '/tmp/none', 'wide=32', 'mid=32', 'beam=80', 'depth=2', 'race=100']
import numpy as np, jax, jax.numpy as jnp, cheese as C, learn as L
key = jax.random.key(3); w = L.start(key); w['w3'] = jax.random.normal(key, w['w3'].shape) * .3; n = 64; g, c = 0.3, 0.1; s = C.fresh(key, n); L.P.beam = 0; go = jax.jit(lambda s, k: L.step(w, s, k, g, c)); same = total = 0
ch = jax.jit(lambda s: C.choices(s, 80)[0]); ah = jax.jit(L.ahead); kn = jax.jit(C.known); cv = jax.jit(L.cover); rv = jax.jit(C.reveal)
one = lambda m, i: jax.tree.map(lambda x: L.pick(x, i[:, None]), m); flat = lambda k: jax.tree.map(lambda x: x[:, 0], k)
for t in range(40):
    key, a, b, d = jax.random.split(key, 4); m = ch(s); alive = m['real'] & ~m['dead'] & (s['left'][:, None] > m['dig']); i = jnp.argmax(jnp.where(alive, m['dig'] * 2 + m['lines'] + jax.random.uniform(a, alive.shape) - (m['board'] != 0).sum(-1), -99), 1); ok = alive.any(1); k = flat(kn(s, one(m, i)))
    real, plan = rv(b, k), ah(k); mr, mp = ch(real), ch(plan); ok = ok & (real['queue'][:, 0] == plan['queue'][:, 0]) & (k['holes'][:, 0] < 10); full = s['queue'][:, 5] < 7          # not compared while Hold is empty: then two pieces can come at once (test_hold.py)
    assert (np.asarray(mr['board'])[np.asarray(ok)] == np.asarray(mp['board'])[np.asarray(ok)]).all()
    live = mr['real'] & ~mr['dead'] & (real['left'][:, None] > mr['dig']); j = jnp.argmax(jnp.where(live, jax.random.uniform(d, live.shape), -1), 1); ok = ok & live.any(1); kr, kp = flat(kn(real, one(mr, j))), flat(kn(plan, one(mp, j))); m2 = (kr['holes'] < 10).sum(-1) - (kp['holes'] < 10).sum(-1); kr = cv(kr, jnp.ones(n, int), m2)
    for x in kr: assert (np.asarray(kr[x])[np.asarray(ok & full)] == np.asarray(kp[x])[np.asarray(ok & full)]).all(), x
    total += int((ok & full).sum()); dead = ~np.asarray(ok); f = C.fresh(d, n, RACE); s = jax.tree.map(lambda x, y: jnp.where(jnp.asarray(dead).reshape((-1,) + (1,) * (x.ndim - 1)), x, y), f, real)
print('plans and real moments that agree', total)
for G in (9, 1, 2):
    if G < 9: s = dict(s, rows=jnp.minimum(s['rows'], G), holes=jnp.where(jnp.arange(9) < G, s['holes'], 10), left=jnp.maximum(s['left'], 9), board=s['board'].at[::2, 1:].set(0))         # every other board without a stack, so that many first locks dig
    L.P.beam = 80; i, v = jax.jit(lambda s: L.think(w, s, g, c))(s); m = ch(s); first = L.prices(w, s, m); best = np.full(n, -1e9); arg = np.zeros(n, int); ends = 0; second = jax.jit(lambda s, m, a: (lambda z: (lambda q: jnp.where(q['real'] & ~q['dead'], (q['dig'] - g) * (1 - c) + (1 - c) ** 2 * L.prices(w, z, q), -1e9).max(1))(C.choices(z, 80)[0]))(L.ahead(flat(C.known(s, one(m, a))))))
    for a in range(80):
        x = np.asarray(second(s, m, jnp.full(n, a))); over = np.asarray(s['left'] == m['dig'][:, a]); wait = np.asarray(C.blind(s, m)[:, a]); here = np.asarray((1 - c) * first[:, a]); x = np.where(np.asarray(m['real'] & ~m['dead'])[:, a], np.where(over, 0, np.where(wait, here, x)) + np.asarray(m['dig'])[:, a] - g, -1e9); ends += (over & np.asarray(m['real'])[:, a]).sum(); arg = np.where(x > best + 1e-5, a, arg); best = np.maximum(best, x)
    ok = best > -1e8; print('boards', ok.sum(), 'first locks with the next row not shown', int((C.blind(s, m) & m['real']).sum()), 'first locks that end the race', ends, 'largest difference of the best worth', np.abs(best - np.asarray(v))[ok].max(), 'same first lock', (arg == np.asarray(i))[ok].mean())
    assert np.abs(best - np.asarray(v))[ok].max() < 1e-4

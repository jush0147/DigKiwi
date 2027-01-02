"""marks.py NET [settings]   how much of a lesson is luck, and how much of it the marker of see.py takes off: the mean square between a lesson and the price, with and without the luck taken off, and between the marker and the lesson."""
import sys; net = sys.argv[1]; sys.argv = [sys.argv[0], 'x'] + sys.argv[2:]
import numpy as np, jax, jax.numpy as jnp, see as E, learn as M
P = M.P; w, r = M.net(net); c = M.its(r); g = r['g']; key = jax.random.key(int(P.seed)); s = E.fresh_(key, P.games, P.race)
run = jax.jit(lambda s, k: jax.lax.scan(lambda s, k: M.step(w, s, k, g, c, 0.0), s, jax.random.split(k, P.steps))); s, _ = run(s, jax.random.fold_in(key, 1)); S = []
for j in range(6):
    s, t = run(s, jax.random.fold_in(key, 2 + j)); y = E.aims(t, g, c)[:-1]; k = jax.tree.map(lambda x: x[:-1], t['k']); f = lambda a: a.reshape((-1,) + a.shape[2:]); on = np.asarray(~(t['dead'] | t['done'])[:-1]).reshape(-1)
    k = jax.tree.map(f, k); S.append(np.stack([np.asarray(x)[on] for x in (f(y), M.price(w, k), k['luck'], E.marker(w, k, k['later'][:, None], k['below'][:, None])[:, 0], k['left'])]))
y, v, l, m, left = np.concatenate(S, 1); q = lambda x: float((x ** 2).mean())
print(f"{net.split('/')[-1]}: {len(y)} lessons. lesson less price {q(y - v):.3f} (spread of the lessons {y.std():.3f}), with the luck off {q(y - l - v):.3f} = {q(y - l - v) / q(y - v):.2f} of it; marker less lesson {q(m - y):.3f}; luck {l.std():.3f}, goes with the surprise {np.corrcoef(l, y - v)[0, 1]:.2f}")
for a, b in ((1, 3), (4, 6), (7, 10), (11, 40), (41, 100)):
    i = (left >= a) & (left <= b)
    if i.sum() > 99: print(f"  {a} to {b} rows left: {i.sum()}, {q((y - v)[i]):.3f} -> {q((y - l - v)[i]):.3f}")

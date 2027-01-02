"""lucky.py NET [settings]   where the surprise in a lesson comes from. games moments are taken from play; each is played on R times with other pieces and holes, drawn by the rules from what the player knew.
luck: how much the lesson moves from one future to the next. error: how far the price is from the mean over futures (no future can explain that). The net must have been trained playing straight, as it plays here. shown: the part of the luck that the next SEE pieces and holes settle."""
import sys; net = sys.argv[1]; R = 16; sys.argv = [sys.argv[0], 'x'] + sys.argv[2:]
import numpy as np, jax, jax.numpy as jnp, see as E, learn as M
P = M.P; w, r = M.net(net); w = w if 's_cell' in w else dict(w, **{'s_' + k: v for k, v in w.items()}, s_later=jnp.zeros((E.SEE, 7, P.wide)), s_below=jnp.zeros((E.SEE, 10, P.wide))); c = M.its(r); g = r['g']; key = jax.random.key(int(P.seed)); step = lambda s, k: E.step(w, s, k, g, c, 0.0); s = E.fresh_(key, P.games, P.race)
play = jax.jit(lambda s, k: jax.lax.scan(step, s, jax.random.split(k, P.steps)))
for j in range(max(1, int(P.race * 1.9 * 0.5 / P.steps))): s, t = play(s, jax.random.fold_in(key, j))
k = jax.tree.map(lambda x: x[-1], t['k']); on = np.asarray(~(t['dead'] | t['done'])[-1]); v = np.asarray(M.price(w, k))
def many(key, same):                                                          # R lessons about each moment; same: the first SEE pieces and holes are alike
    a, b, d = jax.random.split(key, 3); z = jax.tree.map(lambda x: jnp.repeat(x, R, 0), k); f = E.more(a, k) if same else None; z = dict(z, **(jax.tree.map(lambda x: jnp.repeat(x, R, 0), f) if same else E.more(a, z)))
    _, t = jax.lax.scan(step, E.reveal_(b, z), jax.random.split(d, P.steps)); t = {x: t[x] for x in ('v', 'worth', 'dig', 'dead', 'done', 'off', 'fall')}; t = jax.tree.map(lambda x: jnp.concatenate([x[:1], x]), t); return E.aims(t, g, c)[0].reshape(-1, R)
many = jax.jit(many, static_argnums=1); A, B = (np.asarray(many(jax.random.fold_in(key, 99 + i), bool(i))) for i in range(2)); A, B = A[on], B[on]; v = v[on]
luck = A.var(1, ddof=1).mean(); rest = B.var(1, ddof=1).mean(); err = ((A.mean(1) - v) ** 2).mean() - luck / R; se = A.var(1, ddof=1).std() / len(A) ** .5
d = A.mean(1) - v; flat = d.mean() ** 2 - d.var(ddof=1) / len(d); print(f"   every price alike too high or too low: {flat:.3f} of the error, so {err - flat:.3f} (+-{((d - d.mean()) ** 2).std() / len(d) ** .5:.3f}) is between moments")
print(f"{net.split('/')[-1]}: {len(A)} moments. surprise {((A - v[:, None]) ** 2).mean():.3f} = luck {luck:.3f} (+-{se:.3f}) + error of the price {err:.3f}. The next {E.SEE} pieces and holes settle {luck - rest:.3f} of the luck ({(luck - rest) / luck:.0%})", flush=True)

"""Does a race of 100 rows end as in the engine? Random legal play that likes to dig: rows on the screen by the rule, never more than what is left, holes shown = rows on the screen, and a finished race starts again with 100."""
import sys; sys.argv = ['x', '/tmp/none', 'wide=32', 'mid=32', 'race=12', 'stray=0.2', 'deal=0']
import numpy as np, jax, jax.numpy as jnp, cheese as C, learn as L
key = jax.random.key(5); w = L.start(key); n = 256; s = C.fresh(key, n, 12); go = jax.jit(lambda s, k: L.step(w, s, k, 0.3, 0.1)); ends = 0; seen = set()
for t in range(150):
    o = {k: np.asarray(v) for k, v in s.items()}; assert (o['rows'] <= o['left']).all() and (o['rows'] >= 1).all(); assert (o['board'][:, 0] == 1023 ^ (1 << o['holes'][:, 0])).all()
    s, r = go(s, jax.random.fold_in(key, t)); q = {k: np.asarray(v) for k, v in s.items()}; dig, dead, done = (np.asarray(r[x]) for x in ('dig', 'dead', 'done')); assert (done == ((o['left'] == dig) & ~dead)).all(); ends += done.sum(); assert ((np.asarray(r['k']['holes']) < 10).sum(1) == o['rows'] - dig)[~dead].all(); again = dead | done
    assert (q['left'][again] == 12).all() and (q['left'][~again] == (o['left'] - dig)[~again]).all(); seen |= set(zip(o['left'][~again], o['rows'][~again], dig[~again], q['rows'][~again]))
print('races finished', ends); print('left, rows on the screen, dug -> rows', sorted(tuple(map(int, x)) for x in seen if x[0] <= 10)[:40])

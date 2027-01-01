"""test_hold.py     The pieces of cheese.py against the real thing, played side by side by a plain program with an empty Hold: the same pieces can be locked, no piece is seen that is not shown, and every bag holds all seven."""
import os, sys; os.environ['TALL'] = '17'; sys.argv = ['x', 'y', 'tall=17', 'places=128']
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
n = 400; key = jax.random.key(11); s = C.fresh(key, n, 9999); rng = np.random.default_rng(1)
H, Q = np.asarray(s['hand']), np.asarray(s['queue']); dealt = [[H[i], *Q[i, :5]] for i in range(n)]; hold = [None] * n; cur = [0] * n       # the real game: Hold, and which of the dealt pieces is Current
@jax.jit
def go(s, u, k):
    m, _ = C.choices(s, 128, 3); ok = m['real'] & ~m['dead']; i = jnp.argmax(jnp.where(ok, u - m['lines'] * 0 - (m['board'] != 0).sum(-1) * .5, -99), 1)[:, None]; a = jax.tree.map(lambda x: M.pick(x, i), m); q = jax.tree.map(lambda x: x[:, 0], C.known(s, a)); return m['dead'][jnp.arange(n), i[:, 0]], a['swap'][:, 0], q['queue'], q['hand'], C.reveal(k, q)
empty = 0; alive = np.ones(n, bool)
for t in range(60):
    H, Q = np.asarray(s['hand']), np.asarray(s['queue']); dead, sw, kq, kh, s = go(s, jnp.asarray(rng.random((n, 128)) * 3), jax.random.fold_in(key, t)); sw = np.asarray(sw); H2, Q2 = np.asarray(s['hand']), np.asarray(s['queue']); alive &= ~np.asarray(dead)
    for i in np.nonzero(alive)[0]:
        D = dealt[i]; c = cur[i]; mine = H[i] if sw[i] else Q[i, 0]; empty += hold[i] is None
        # the real game: what does it lock, pressing Hold or not
        if hold[i] is None: real, hold2, c2 = (D[c], None, c + 1) if sw[i] else (D[c + 1], D[c], c + 2)
        else: real, hold2, c2 = (hold[i], D[c], c + 1) if sw[i] else (D[c], hold[i], c + 1)
        assert real == mine, (t, i)
        new = [x for x in Q2[i] if x < 7]; seen = ([] if hold2 is None else [hold2]) + D[c2:]; shown = c2 + 6                   # Current and Next-5 from now on
        have = ([H2[i]] + new) if hold2 is None else new                       # Hold empty: its first piece is the real Current
        D[c2:] = have; assert len(D) == shown, (t, i, len(D), shown); assert D[c2:][:len(seen) - (hold2 is not None)] == seen[(hold2 is not None):], (t, i); assert hold2 is None or H2[i] == hold2; hold[i], cur[i] = hold2, c2
for i in range(n):
    for b in range(0, len(dealt[i]) - 6, 7): assert sorted(dealt[i][b:b + 7]) == list(range(7))
print('games', n, 'still alive', int(alive.sum()), 'locks with an empty Hold', empty, 'of', sum(cur), ': the same as the real game')

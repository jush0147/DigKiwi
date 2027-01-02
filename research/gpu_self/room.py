"""room.py OUT NET LOCKS [settings]: how many real places each depth of think() has to price, per board, against the room of pack. Nothing is changed: pack=0 here, and choices() is only watched."""
import sys; net, L = sys.argv[2], int(sys.argv[3]); sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[4:]
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
P = M.P; w, r = M.net(net); seen = []; old = C.choices
def watched(s, K, rounds=3):
    m, cut = old(s, K, rounds); jax.debug.callback(lambda x: seen.append(np.asarray(x)), m['real'].sum(1), ordered=True); return m, cut
C.choices = watched; key = jax.random.key(int(P.seed) + 99)
f = jax.jit(lambda s, k: M.step(w, s, k, r['g'], M.its(r), 0.0)); s = C.fresh(key, P.games, P.race)
rows = []; done = np.zeros(P.games, bool)
for t in range(L):
    seen.clear(); s, o = f(s, jax.random.fold_in(key, t)); jax.effects_barrier(); d = [x for x in seen if x.size == P.games * P.beam]; done |= np.asarray(o['done'])
    rows.append([seen[0].mean()] + [x.mean() for x in d] + [x.reshape(P.games, -1).mean(1).std() for x in d])
rows = np.array(rows); D = P.depth - 1; np.save(sys.argv[1] + '.room.npy', rows); print('races done', done.mean())
print('calls', rows.shape); print('mean per board by depth (0 = the lock itself), over all locks', rows[:, :D + 1].mean(0).round(1)); print('largest mean of one lock number, by depth', rows[:, :D + 1].max(0).round(1), 'at lock', rows[:, :D + 1].argmax(0)); print('spread between games by depth', rows[:, D + 1:].mean(0).round(1))

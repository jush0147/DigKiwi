"""stacks.py OUT NET LOCKS [settings]: the stacks (seven rows) a network of learn.py passes through in its first LOCKS locks, one game a line, for research/fresh/boards.py."""
import sys; net, L = sys.argv[2], int(sys.argv[3]); sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[4:]
import numpy as np, jax, learn as M, cheese as C
P = M.P; w, r = M.net(net); key = jax.random.key(int(P.seed)); s = C.fresh(key, P.games, P.race); f = jax.jit(lambda s, k: M.step(w, s, k, r['g'], M.its(r), 0.0)); B = []; dug = 0
for t in range(L):
    b = np.asarray(s['board'][:, 1:8]).astype(object); B.append(sum(b[:, y] << 10 * y for y in range(7))); s, o = f(s, jax.random.fold_in(key, t)); dug += np.asarray(o['dig']).sum()
open(sys.argv[1] + '.boards.txt', 'w').writelines(' '.join(map(str, x)) + '\n' for x in np.array(B).T); print(net.split('/')[-1], 'rows dug per lock', round(dug / L / P.games, 4), flush=True)

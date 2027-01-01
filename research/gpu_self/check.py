"""check.py FILE [ROUNDS..]     Are the resting places of cheese.py the ones of the engine? FILE: output of the example landing_sets."""
import sys, numpy as np, jax, jax.numpy as jnp, cheese as C
L = [l.split() for l in open(sys.argv[1])]; n = len(L)
piece = np.array([int(l[0]) for l in L]); board = np.zeros((n, C.R), np.int32); board[:, 0] = [1023 ^ 1 << int(l[1]) for l in L]
board[:, 1:11] = [[int(x) for x in l[2].split(',')] for l in L]
for rounds in [int(x) for x in sys.argv[2:]] or (4, 0):
    f = jax.jit(lambda b, p: C.resting(b, p, rounds)); got = np.concatenate([np.asarray(f(board[i:i + 4096], piece[i:i + 4096])) for i in range(0, n, 4096)])
    more = less = places = bad = 0
    for i, l in enumerate(L):
        want = set(l[3:]); have = set()
        for r, y, x in zip(*np.nonzero(got[i][..., None] >> np.arange(10) & 1)): have.add('/'.join(f'{y + k}:{m << x}' for k, m in enumerate(C.MASK[piece[i], r]) if m))
        places += len(want); more += len(have - want); less += len(want - have); bad += have != want
        if rounds == 0 and have != want and bad < 4: print(l[:3], 'only ours', have - want, 'only engine', want - have)
    print(f'rounds {rounds or "all"}: {n} boards and pieces, {places} places, not in the engine {more}, missing {less}, boards that differ {bad}', flush=True)

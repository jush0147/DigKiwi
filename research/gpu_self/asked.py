"""asked.py OUT.json NET QUESTIONS.json [beam=B depth=D ..]     The questions of #441 (Astra 1): one position, two numbers of pieces left, and no lock is the best for both. Each is shown to a player twice, with one number at a time.
It learns nothing and sees the questions only, never the answers. Writes one pair of locks a question, in the form that research/cover_stop/score.py reads. A player of learn.py cannot be told a number, so it gives the same lock twice."""
import sys, json; net, file = sys.argv[2:4]; sys.argv = ['x', sys.argv[1], *sys.argv[4:]]
import numpy as np, jax.numpy as jnp, curve, learn as M, cheese as C
P = M.P; w, r = M.net(net); Q = json.load(open(file)); N = C.NAMES.index
def position(o):
    G = o['garbage_rows']; rows = o['rows']; gone = [int(np.log2(C.FULL ^ x)) for x in rows[:G]][::-1]; shown = [N(o['current']), *map(N, o['next'])]; part = o['locked'] % 7        # Current, Hold and Next-5 are 7 pieces, so this many of the last ones shown came out of the bag now open
    stack = ([C.FULL ^ (1 << gone[0])] + rows[G:] + [0] * C.R)[:C.R]; assert o['hold'] and not any(rows[G + C.R - 1:]) and len(set(shown[6 - part:])) == part
    return dict(board=stack, holes=(gone + [10] * 9)[:9], rows=G, left=o['remaining'], hand=N(o['hold']), queue=shown, bag=(127 & ~sum(1 << p for p in shown[6 - part:])) if part else 0)
s = [position(q['observation']) for q in Q]; s = {k: jnp.array([x[k] for x in s], jnp.int32) for k in s[0]}; told = np.array([q['budgets'] for q in Q]); m, cut = C.choices(s, P.places, P.rounds); assert not int(cut.sum())
def lock(b):
    if 'ask1' in w: return curve.think(w, s, b, 0) if P.beam else jnp.argmax(curve.chances(w, s, m, b)[0], 1)
    if P.beam: return M.think(w, s, r['g'], float(P.far))[0]
    c = float(P.far); return jnp.argmax(jnp.where(m['real'], jnp.where(m['dead'], -1e6, m['dig'] - r['g'] + (1 - c) * M.prices(w, s, m)), -1e9), 1)
def key(i):                                                                   # the same lock in their numbers: found again by trying every place, so that a board and a piece say which one it is
    k = np.asarray(i); out = []
    rest = [np.asarray(C.resting(s['board'], p, P.rounds)) for p in (s['queue'][:, 0], s['hand'])]; a = {x: np.asarray(m[x])[np.arange(len(k)), k] for x in ('board', 'dig', 'swap', 'lines')}
    for n in range(len(k)):
        u = int(a['swap'][n]); p = int((s['hand'] if u else s['queue'][:, 0])[n]); new = []
        for q in range(4):
            for y in range(C.LOW):
                for x in range(10):
                    if rest[u][n, q, y] >> x & 1:
                        b, l, d = C.lock(s['board'][n], p, q, jnp.int32(y), jnp.int32(x))
                        if (np.asarray(b.at[0].set(0)) == a['board'][n]).all() and int(d) == a['dig'][n] and int(l) == a['lines'][n]: new.append(4096 * p + 512 * q + 32 * x + y)
        assert len(new) == 1, (n, new); out.append(new[0])
    return out
a, b = (key(lock(jnp.array(told[:, j], jnp.int32))) for j in (0, 1)); json.dump([dict(id=q['id'], early=x, late=y) for q, x, y in zip(Q, a, b)], open(sys.argv[1], 'w')); print(net.split('/')[-1], P.beam, P.depth, 'another lock for the other number:', sum(x != y for x, y in zip(a, b)), 'of', len(Q))

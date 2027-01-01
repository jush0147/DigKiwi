"""test_engine.py TRACE..     Whole games of the project's own simulator (digkiwi-play --seed N --trace, the Jstris rules, Hold empty at the start) followed lock by lock with cheese.py: is the real next moment among the ones cheese.py gives, and is everything
that is public then the same (stack, garbage rows and holes, rows left, Hold, Next, rest of the bag)? Then the openings cheese.py deals."""
import os, sys, json; os.environ['TALL'] = '17'; files = sys.argv[1:]; sys.argv = ['x', 'y']
import numpy as np, jax, jax.numpy as jnp, cheese as C
ID = {c: i for i, c in enumerate(C.NAMES)}; now, then, ends = [], [], []
def state(o, mask):
    g = o['garbage_rows']; hole = [int(np.log2(1023 ^ r)) for r in o['rows'][:g]][::-1]; board = [1023 ^ 1 << hole[0]] + o['rows'][g:]; board = (board + [0] * C.R)[:C.R]; nx = [ID[c] for c in o['next']]; cur = ID[o['current']]
    return dict(board=board, holes=hole + [10] * (9 - g), rows=g, left=o['remaining'], hand=cur if o['hold'] is None else ID[o['hold']], queue=nx + [8] if o['hold'] is None else [cur] + nx, bag=mask)
for f in files:
    T = [json.loads(l) for l in open(f)]; end = T[-1] if 'status' in T[-1] else None; T = [t for t in T if 'observation' in t]; Z = [state(t['observation'], t['mask']) for t in T]; now += Z[:-1]; then += Z[1:]
    if end and end['status'] == 'finish': ends.append(Z[-1])
stack = lambda Z: {k: jnp.array(np.array([z[k] for z in Z]), jnp.int32) for k in Z[0]}; ch = jax.jit(lambda s: (lambda m: (m, C.known(s, m)))(C.choices(s, 128, 0)[0])); bad = []; high = 0
for a in range(0, len(now), 256):
    A, B = now[a:a + 256], then[a:a + 256]; m, k = ch(stack(A + [A[0]] * (256 - len(A)))); m, k = ({x: np.asarray(y) for x, y in z.items()} for z in (m, k))
    for i, b in enumerate(B):
        q = k['queue'][i]; seen = (k['holes'][i] < 10).sum(-1); full = 127; ok = m['real'][i] & ~m['dead'][i] & (k['board'][i][:, 1:] == np.array(b['board'])[1:]).all(-1) & (k['rows'][i] == b['rows']) & (k['left'][i] == b['left']) & (k['hand'][i] == b['hand'])
        ok &= np.array([(k['holes'][i][j][:seen[j]] == b['holes'][:seen[j]]).all() for j in range(len(ok))]); new = [x for x in b['queue'] if x < 7]
        ok &= np.array([[x for x in q[j] if x < 7] == new[:sum(x < 7 for x in q[j])] and len(new) + (8 in b['queue']) == 6 and (8 in b['queue']) == (8 in q[j]) for j in range(len(ok))])
        for j in np.nonzero(ok)[0]:                                            # the rest of the bag once the new pieces are out
            bag = int(k['bag'][i][j])
            for p in new[sum(x < 7 for x in q[j]):]: bag = bag or 127; ok[j] &= bool(bag >> p & 1); bag &= ~(1 << p)
            ok[j] &= bag == b['bag'] or (bag in (0, 127) and b['bag'] in (0, 127))
        high = max(high, b['rows'] + max([r for r, x in enumerate(b['board']) if x] + [0]))
        if not ok.any(): bad.append((a + i, now[a + i], b))
m, k = ch(stack(ends + [ends[0]] * (256 - len(ends)))); last = [(np.asarray(m['real'][i] & ~m['dead'][i]) & (np.asarray(k['left'][i]) == 0)).any() for i in range(len(ends))]
print('games', len(files), 'locks', len(now), 'with an empty Hold', sum(8 in z['queue'] for z in now), 'not the same', len(bad), 'races that end as they should', sum(last), 'of', len(ends), 'highest', high, 'rows'); [print(x) for x in bad[:3]]
n = 400000; s = C.fresh(jax.random.key(1), n, 100); a, b = np.asarray(s['hand']), np.asarray(s['queue'][:, 0]); P = np.zeros((7, 7)); np.add.at(P, (a, b), 1); ok = [(C.NAMES[i], C.NAMES[j]) for i in range(7) for j in range(7) if P[i, j] == 0 and i != j]
print('openings', n, 'pairs never dealt first', ok, 'the others between', P[P > 0].min() / n, 'and', P.max() / n, '(1/40 = .025)'); six = np.sort(np.concatenate([a[:, None], np.asarray(s['queue'])[:, :5]], 1), 1); print('six different pieces always', bool((np.diff(six, axis=1) > 0).all()))

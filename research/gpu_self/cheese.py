"""The cheese race for many games at once in JAX: shapes, where a piece can come to rest (Jstris SRS with 180s), line clears, garbage and the 7-bag.
Board: [N, R] rows of 10 bits, row 0 is the top garbage row (one hole), the stack is above it. Only that row matters: two rows in a run never share their hole."""
import json, os
import numpy as np, jax, jax.numpy as jnp
from jax import lax
HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = 'IOTSZJL'; H = int(os.environ.get('TALL', 10)); Y = H + 6; R = Y + 3; FULL = 1023          # H: rows of stack allowed above the garbage. Above 10: the real field, garbage and stack together at most 20 rows
def tables(path=None):
    G = json.load(open(path or os.path.join(HERE, '../../support/guideline.json')))['minos']
    cell = np.zeros((7, 4, 4, 2), int); kick = np.zeros((7, 4, 3, 5, 3), int); same = np.zeros((7, 4), int)
    for p, n in enumerate(NAMES):
        m = G[n]; w = m['width']; off = []
        for r in range(4):
            c = [tuple(x) for x in m['coords']]
            for _ in range(r): c = [(w - 1 - x, y) for y, x in c]            # clockwise, rows count upwards
            o = min(y for y, _ in c), min(x for _, x in c); off.append(o)
            cell[p, r] = sorted((y - o[0], x - o[1]) for y, x in c)
        for r in range(4): same[p, r] = next(q for q in range(4) if (cell[p, q] == cell[p, r]).all())
        half = [[(0, 0), (1, 0)], [(0, 0), (0, 1)], [(0, 0), (-1, 0)], [(0, 0), (0, -1)]]
        for r in range(4):
            for t, (to, ks) in enumerate([((r + 1) % 4, m['kicks'].get(f'>{(r + 1) % 4}', [(0, 0)])), ((r + 3) % 4, m['kicks'].get(f'<{(r + 3) % 4}', [(0, 0)])),
                                          ((r + 2) % 4, half[r] if n != 'O' else [(0, 0)])]):
                for k, (y, x) in enumerate(ks): kick[p, r, t, k] = y + off[to][0] - off[r][0], x + off[to][1] - off[r][1], 1
    return cell, kick, same
CELL, KICK, SAME = tables()
MASK = np.zeros((7, 4, 4), np.int32)                                        # rows of a shape, bottom first
for p in range(7):
    for r in range(4):
        for y, x in CELL[p, r]: MASK[p, r, y] |= 1 << x
TO = np.array([[(r + 1) % 4, (r + 3) % 4, (r + 2) % 4] for r in range(4)])
LIST = [(r, t, k) for r in range(4) for t in range(3) for k in range(5 if t < 2 else 2)]
FROM = np.array([r for r, _, _ in LIST]); GOAL = np.array([TO[r, t] for r, t, _ in LIST]); ORDER = np.array([k for _, _, k in LIST]); KICKS = np.stack([KICK[:, r, t, k] for r, t, k in LIST], 1)
def side(a, x): return jnp.where(x >= 0, (a << jnp.maximum(x, 0)) & FULL, a >> jnp.maximum(-x, 0))       # every column + x
def rows_up(a, dy, values):                                                 # every row + dy, dy one of a few values: plain shifts and a choice are much faster than looking up
    o = jnp.zeros_like(a)
    for v in values: o = jnp.where(dy[..., None] == v, up(a, v) if v > 0 else down(a, -v) if v < 0 else a, o)
    return HOLD(o)
STEPS = sorted(set(KICKS[..., 0].ravel())); BACK = sorted(-v for v in STEPS)
def up(a, s): return jnp.concatenate([jnp.zeros_like(a[..., :s]), a[..., :-s]], -1)                     # every row + s
def down(a, s): return jnp.concatenate([a[..., s:], jnp.zeros_like(a[..., :s])], -1)
HOLD = lax.optimization_barrier                                              # without it XLA works the same things out again and again (8 times slower)
LEFT, RIGHT = (lambda z, n: z >> n), (lambda z, n: (z << n) & FULL)
def smear(s, v, f):
    """Everything reached from s by steps of f inside v."""
    for n in (1, 2, 4, 8) + (16,) * (v.shape[-1] > 16 and f is down): s, v = HOLD((s | (v & f(s, n)), v & f(v, n)))
    return s
def resting(board, piece, rounds=4):
    """[N, R] boards, [N] pieces -> [N, 4, Y] bits: lowest left corner of the shape in rotation r at row y where it can lock. Equal shapes are given once.
    As in the engine a piece falls all the way after every key, so it only moves on from places where it rests. Few rounds can only miss places."""
    board = board.astype(jnp.int16); free = ~board & FULL; c = jnp.asarray(CELL, jnp.int16)[piece]      # N 4 4 2
    valid = jnp.full((board.shape[0], 4, Y), FULL, jnp.int16); wide = jnp.broadcast_to(free[:, None], (board.shape[0], 4, R))
    for k in range(4): valid &= rows_up(wide, -c[:, :, k, 0], range(-3, 1))[..., :Y] >> c[:, :, k, 1][:, :, None]
    top = Y - jnp.argmax((board[:, Y - 1::-1] != 0), 1)                      # rows up to the highest cell
    valid = HOLD(valid); rest = HOLD(valid & ~up(valid, 1))
    def fall(a): return smear(a & valid, valid, down) & rest
    s = fall(jnp.where(jnp.arange(Y)[None] >= top[:, None], FULL, 0).astype(jnp.int16)[:, None])
    K = jnp.asarray(KICKS, jnp.int16)[piece]; dy, dx = K[..., 0], K[..., 1]             # N 54
    def move(a, dy, dx, values=STEPS): return side(rows_up(a, dy, values), dx[..., None])     # a [N, k, Y], dy dx [N, k]: every spot + (dy, dx)
    fits = HOLD(jnp.where(K[..., 2:] == 1, move(valid[:, GOAL], -dy, -dx, BACK), 0))      # spots of the source from which kick k fits
    before = jnp.stack([jnp.zeros_like(fits[:, 0])] * len(FROM), 1)           # and from which an earlier kick of the same turn did
    for j in range(1, 5): before = before | jnp.where((ORDER >= j)[None, :, None], fits[:, np.maximum(np.arange(len(FROM)) - j, 0)], 0)
    fits = HOLD(fits & ~before)
    def turn(s):
        s = HOLD(smear(s, rest, LEFT) | smear(s, rest, RIGHT)); new = HOLD(move(s[:, FROM] & fits, dy, dx))
        return s | fall(HOLD(LEFT(s, 1) | RIGHT(s, 1) | jnp.stack([jnp.bitwise_or.reduce(new[:, GOAL == q], axis=1) for q in range(4)], 1)))
    if rounds:
        for _ in range(rounds): s = turn(s)
    else: s = lax.while_loop(lambda z: (z[0] != z[1]).any(), lambda z: (z[1], turn(z[1])), (s, turn(s)))[1]
    rest = s
    first = jnp.asarray(SAME)[piece]                                         # N 4
    return jnp.stack([jnp.bitwise_or.reduce(jnp.where((first == q)[:, :, None], rest, 0), axis=1) for q in range(4)], 1)
def lock(board, piece, r, y, x):
    """Boards after one lock, all arrays [..]; also rows cleared and whether the garbage row went."""
    m = jnp.asarray(MASK)[piece, r] << x[..., None]                          # .. 4
    at = jnp.arange(R) - y[..., None]
    b = board | jnp.where((at >= 0) & (at < 4), jnp.take_along_axis(m, jnp.clip(at, 0, 3), -1), 0)
    b = HOLD(b); full = HOLD(b == FULL); dig = full[..., 0]
    gone = full.at[..., 0].set(False); row = jnp.arange(R)                    # row 0 is replaced by the next garbage row, not dropped
    for j in (3, 2, 1, 0):
        cut = jnp.take_along_axis(gone, jnp.minimum(y + j, R - 1)[..., None], -1); b = HOLD(jnp.where(cut & (row >= (y + j)[..., None]), down(b, 1), b))
    return b, full.sum(-1), dig
WEIGHT = np.array([1, 2, 2, 2, 2, 2, 2, 2, 2, 1.0]); NEXT = np.tile(WEIGHT, (10, 1)) * (1 - np.eye(10)); NEXT = np.cumsum(NEXT / NEXT.sum(1, keepdims=True), 1)
def hole_after(key, last):                                                    # Jstris: round(9 * u) again until it is another column than the row before
    return jnp.minimum((jax.random.uniform(key, last.shape)[..., None] >= jnp.asarray(NEXT)[last]).sum(-1), 9)
def draw(key, bag):                                                           # a piece out of the bag (bits), and what is left of it (0: a new bag comes)
    bag = jnp.where(bag == 0, 127, bag); p = jnp.argmax(jnp.where(bag[..., None] >> jnp.arange(7) & 1, jax.random.uniform(key, bag.shape + (7,)), -1), -1)
    return p, bag & ~(1 << p)
def holes_after(key, holes, seen, want):
    """Garbage rows number seen .. want-1 appear. holes [N, 9]."""
    ks = jax.random.split(key, 9); out = [jnp.where((seen > 0) | (want < 1), holes[:, 0], (jax.random.randint(ks[0], seen.shape, 0, 18) + 1) // 2)]
    for i in range(1, 9): out.append(jnp.where((i >= seen) & (i < want), hole_after(ks[i], jnp.clip(out[-1], 0, 9)), holes[:, i]))
    return jnp.stack(out, 1)
ENDLESS = 9999
OPEN = np.array([(a, b) for a in range(7) for b in range(7) if a != b and {NAMES[a], NAMES[b]} != {'S', 'Z'}])       # Jstris deals the first bag again until it does not begin with S and Z
def fresh(key, n, race=ENDLESS):
    """A new race of so many rows (endless if not given): at most nine rows of garbage on the screen, and six pieces: Current and Next-5. Hold is empty.
    With an empty Hold, to lock Current or to press Hold and lock the first of Next is the same as with Current in Hold and the first of Next in play. So that is how it is written down; the one thing that differs is that the last of the
    six pieces after it has not come yet. It stands as 8 (not shown, and Hold is empty). Whoever locks the first of Next has used Hold and sees one piece more from then on."""
    k = jax.random.split(key, 9); two = jnp.asarray(OPEN)[jax.random.randint(k[0], (n,), 0, len(OPEN))]; bag = 127 & ~(1 << two[:, 0]) & ~(1 << two[:, 1]); q = [two[:, 0], two[:, 1]]
    for i in range(2, 6): p, bag = draw(k[i], bag); q.append(p)
    q.append(jnp.full(n, 8))
    left = jnp.broadcast_to(race, (n,)); rows = jnp.minimum(left, 9); holes = holes_after(k[8], jnp.zeros((n, 9), jnp.int32), jnp.zeros(n, jnp.int32), rows); holes = jnp.where(jnp.arange(9) < rows[:, None], holes, 10); board = jnp.zeros((n, R), jnp.int32).at[:, 0].set(FULL ^ (1 << holes[:, 0]))
    return dict(board=board, holes=holes, rows=rows, left=left, hand=q[0], queue=jnp.stack(q[1:], 1), bag=bag)
LOW = H + 1                                                                   # places are looked for up to this row
def high(b): return (jnp.where(b[..., 1:] != 0, jnp.arange(1, R), 0)).max(-1)
def choices(s, K, rounds=3):
    """Every legal lock of every game, at most K (the lowest ones): boards after it, whether it digs, rows cleared, whether Hold was pressed, which are real, and how many were left out."""
    n = s['hand'].shape[0]; far = s['queue'][:, 0] > 6; two = jnp.concatenate([jnp.minimum(s['queue'][:, 0], 6), s['hand']]); rest = resting(jnp.concatenate([s['board']] * 2), two, rounds)[:, :, :LOW]
    bit = (rest[..., None] >> jnp.arange(10) & 1).reshape(2, n, 4, LOW, 10); bit = bit.at[1].multiply((s['hand'] != s['queue'][:, 0])[:, None, None, None]) * ~far[:, None, None, None]        # a piece nobody knows yet cannot be locked
    flat = bit.transpose(1, 3, 0, 2, 4).reshape(n, -1).astype(jnp.int32); c = HOLD(jnp.cumsum(flat, 1))
    at = jax.vmap(lambda a: jnp.searchsorted(a, jnp.arange(1, K + 1)))(c); real = at < flat.shape[1]; at = jnp.minimum(at, flat.shape[1] - 1)
    at, real = HOLD((at, real)); y, w, r, x = HOLD((at // 80, at // 40 % 2, at // 10 % 4, at % 10))
    b, lines, dig = lock(s['board'][:, None], jnp.where(w == 1, s['hand'][:, None], s['queue'][:, :1]), r, y, x)
    none = ~real[:, :1]                                                       # nothing below the limit: lost, whatever it does
    return dict(board=b.at[..., 0].set(0), dig=dig.astype(jnp.int32), lines=lines, swap=w, real=real.at[:, 0].set(True), dead=(b[..., H + 1:] != 0).any(-1) | none | (H > 10 and high(b) > 20 - refill(s['rows'][:, None], lines, dig, s['left'][:, None] - dig))), jnp.maximum(c[:, -1] - K, 0)
def refill(rows, lines, dig, goal):                                           # rows on the screen once the garbage has come up; goal: rows still to be dug after this lock
    left = rows - dig; return jnp.minimum(goal, jnp.where(lines == 0, 9, jnp.where((dig == 1) & (left < 3), left + 1, left)))
def blind(s, a):
    """Is the garbage row on top one whose hole has not shown yet, after each lock? It will have shown by the next decision, so a plan over what is known now ends here: to go on as if it could not be dug would be wrong."""
    return (jnp.where(a['dig'] == 1, s['holes'][:, 1:2], s['holes'][:, :1]) > 9) & (s['left'][:, None] > a['dig'])
def known(s, a):
    """What is public right after a lock, before the next piece and new garbage show: a has [N, ..] locks."""
    q = s['queue'][:, 1:]; d = a['dig']; e = (slice(None),) + (None,) * (d.ndim - 1); left = s['rows'][e] - d
    i = jnp.arange(9) + d[..., None]; h = jnp.take_along_axis(jnp.broadcast_to(s['holes'][e], d.shape + (9,)), jnp.minimum(i, 8), -1)
    return dict(board=a['board'], holes=jnp.where(jnp.arange(9) < left[..., None], h, 10), rows=refill(s['rows'][e], a['lines'], d, s['left'][e] - d), left=s['left'][e] - d,
                hand=jnp.where(a['swap'] == 1, s['queue'][:, 0][e], s['hand'][e]), queue=jnp.concatenate([jnp.broadcast_to(q[:, :4][e], d.shape + (4,)), jnp.where((q[:, 4][e] == 8) & (a['swap'] == 0), 7, q[:, 4][e])[..., None]], -1), bag=jnp.broadcast_to(s['bag'][e], d.shape))
def reveal(key, k):
    """The next piece and the new garbage rows come. With Hold empty until now (last of Next 7 or 8) the piece that was still missing comes, and one more if Hold has just been used (7)."""
    a, b = jax.random.split(key); last = k['queue'][:, -1]; x, rest = draw(jax.random.fold_in(a, 1), k['bag']); k = dict(k, queue=k['queue'].at[:, -1].set(jnp.where(last > 6, x, last)), bag=jnp.where(last > 6, rest, k['bag'])); seen = (k['holes'] < 10).sum(-1); p, bag = draw(a, k['bag']); p, bag = jnp.where(last == 8, 8, p), jnp.where(last == 8, k['bag'], bag); holes = holes_after(b, jnp.where(k['holes'] < 10, k['holes'], 0), seen, k['rows'])
    return dict(board=k['board'].at[:, 0].set(FULL ^ (1 << holes[:, 0])), holes=holes, rows=k['rows'], left=k['left'], hand=k['hand'], queue=jnp.concatenate([k['queue'], p[:, None]], 1), bag=bag)

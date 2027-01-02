"""see.py OUT [NAME=VALUE ..]     learn.py, marked by somebody who can see the future. The player sees what it always saw, while it learns and in exams; nothing of its play or its network changes.
A lesson says what a place turned out to be worth, and much of that is luck with the pieces and holes that came. Here a second network, the marker, is shown the next SEE pieces and SEE holes nobody can see yet and learns what the lesson will say.
The luck in a lesson is then: what the marker expects of the future that came, less what it expects on average of DRAWS other futures drawn by the same rules from what the player knew. The player learns from the lesson less its luck.
On average over all futures the luck is nothing, however bad the marker is: what is to be learned stays the same, only with less noise (the idea is the user's; control variate; AIVAT does it for poker).
see=0: learn.py itself. The coming pieces and holes are drawn SEE ahead by the same rules as before and kept with the game; that is the only thing changed in the simulator, and the player never gets them."""
import sys; A = {k: next((int(float(a.split('=')[1])) for a in sys.argv if a.startswith(k + '=')), v) for k, v in dict(see=8, draws=8).items()}; sys.argv = [a for a in sys.argv if a.split('=')[0] not in A]
import jax, jax.numpy as jnp, learn as M, cheese as C
from jax import lax
P = M.P; SEE, DRAWS = A['see'], A['draws']; known, reveal, fresh, start, flip, step, aims, loss, conceal = C.known, C.reveal, C.fresh, M.start, M.flip, M.step, M.aims, M.loss, M.conceal; HID = 'later', 'deep', 'below'
def pieces(key, bag, n):                                                      # the next n pieces after what is known, and the bag after them
    def f(b, k): p, b = C.draw(k, b); return b, p
    b, p = lax.scan(f, bag, jax.random.split(key, n)); return jnp.moveaxis(p, 0, -1), b
def holes(key, last, n):
    def f(h, k): h = C.hole_after(k, h); return h, h
    return jnp.moveaxis(lax.scan(f, last, jax.random.split(key, n))[1], 0, -1)
def deepest(k): return jnp.take_along_axis(k['holes'], jnp.maximum((k['holes'] < 10).sum(-1) - 1, 0)[..., None], -1)[..., 0]
def more(key, k): a, b = jax.random.split(key); p, bag = pieces(a, k['bag'], SEE); return dict(later=p, deep=bag, below=holes(b, deepest(k), SEE))
def fresh_(key, n, race=C.ENDLESS): s = fresh(key, n, race); return dict(s, **more(jax.random.fold_in(key, 77), s))
def known_(s, a): k = known(s, a); d = a['dig']; e = (slice(None),) + (None,) * (d.ndim - 1); return dict(k, **{x: jnp.broadcast_to(s[x][e], d.shape + s[x].shape[1:]) for x in HID if x in s})
def reveal_(key, k):
    """The same as cheese.reveal, but what comes was drawn before: one piece, two if Hold has just been used for the first time."""
    a, b = jax.random.split(key); last = k['queue'][:, -1]; p, deep = pieces(a, k['deep'], 2); L = jnp.concatenate([k['later'], p], 1); two = last == 7; take = lambda x, i: jnp.take_along_axis(x, i, 1)
    gone = lambda bag, p: (lambda b: b & ~(1 << p))(jnp.where(bag == 0, 127, bag)); x, y = L[:, 0], L[:, 1]; bag = gone(k['bag'], x); bag = jnp.where(two, gone(bag, y), bag); new = jnp.where(last == 8, 8, jnp.where(two, y, x))
    q = jnp.concatenate([k['queue'].at[:, -1].set(jnp.where(last > 6, x, last)), new[:, None]], 1); later = take(L, jnp.arange(SEE) + 1 + two[:, None]); deep = jnp.where(two, deep, gone(k['deep'], p[:, 0]))
    seen = (k['holes'] < 10).sum(-1); H = jnp.concatenate([k['below'], holes(b, k['below'][:, -1], 9)], 1); n = jnp.maximum(k['rows'] - seen, 0); i = jnp.arange(9)
    h = jnp.where((i >= seen[:, None]) & (i < k['rows'][:, None]), take(H, jnp.clip(i - seen[:, None], 0, SEE + 8)), k['holes']); below = take(H, jnp.arange(SEE) + n[:, None])
    return dict(board=k['board'].at[:, 0].set(C.FULL ^ (1 << h[:, 0])), holes=h, rows=k['rows'], left=k['left'], hand=k['hand'], queue=q, bag=bag, later=later, deep=deep, below=below)
def start_(key):
    w = start(key); a, b, c = jax.random.split(jax.random.fold_in(key, 78), 3); return dict(w, **{'s_' + k: v for k, v in start(a).items()}, s_later=jax.random.normal(b, (SEE, 7, P.wide)) * 0.2, s_below=jax.random.normal(c, (SEE, 10, P.wide)) * 0.2)
def marker(w, k, later, below):                                               # later, below [N, D, SEE]: D futures of each moment
    w = {x[2:]: v for x, v in w.items() if x[:2] == 's_'}; x = M.public(w, k) + M.cells(w, k['board'], k['rows'], k['left'])
    return M.rest(w, x[:, None] + sum(w['later'][i][later[..., i]] + w['below'][i][below[..., i]] for i in range(SEE)))
def luck(w, k, key):
    f = jax.vmap(lambda z: more(z, k), out_axes=1)(jax.random.split(key, DRAWS)); v = marker(w, k, jnp.concatenate([k['later'][:, None], f['later']], 1), jnp.concatenate([k['below'][:, None], f['below']], 1)); return v[:, 0] - v[:, 1:].mean(1)
def step_(w, s, key, *a): s, t = step(w, s, key, *a); t['k'] = dict(t['k'], luck=luck(w, t['k'], jax.random.fold_in(key, 79))); return s, t
def aims_(t, g, c): return aims(t, g, c) - t['k']['luck']
def conceal_(key, k): return dict(conceal(key, k), open={x: k[x] for x in ('queue', 'bag', 'holes')})
def loss_(w, k, aim, on):                                                     # the player from the lesson less its luck, the marker from the lesson as it was (and it sees the moment uncovered)
    o = dict(k, **k['open']); e = marker(w, o, k['later'][:, None], k['below'][:, None])[:, 0] - (aim + k['luck']); return loss(w, k, aim, on) + (e * e * on).sum() / on.sum()
if SEE:
    assert not (P.pure or P.stray or P.deal or P.beam or P.mirror or P.mixed) and P.hide, 'not thought about'
    C.known, C.reveal, C.fresh, M.start, M.step, M.aims, M.loss, M.conceal = known_, reveal_, fresh_, start_, step_, aims_, loss_, conceal_; M.flip = lambda k: k; M.S.update(A)
if __name__ == '__main__': M.main()

"""bold.py OUT [NAME=VALUE ..]     learn.py with another goal, and nothing else changed: not the fewest pieces on average, but the most points, where a race is worth about twice as much for every piece less (any number of times, no limit).
Twice as much for a piece less is how rare such races are around a record. What is an ordinary race is then worth next to nothing, and which result counts as one point makes no difference to any lock: if the record moves, the table has moved with it.
So the player need not be told how many pieces it has used (Neon, #440: exponential utility in the log domain; #143, #281, #285 used it on V2 Wide).
bold: a race in which the same pieces dug one row more is worth e^bold times as many points (1.35: #285 and #450). 0: learn.py itself. A piece costs the
pace of the player itself, as in learn.py, so a piece less is worth e^(bold * pace): 1.4 times for a beginner, 1.8 times for big, 2 times at 1.9 pieces a row (Astra 2 and Neon, #440). even=1 makes it 2 from the start, but then a beginner
is far behind after the same 6M locks (PLAN.md). Whether it only needs longer is not known yet: it was still getting better when it stopped.
V is now what a sure thing would have to be worth: (1 / bold) log E exp(bold * rows). Over what is certain (its own choice, the known pieces) nothing changes. Over chance it is this mean in place of the plain one, so two things are different: how
what came later is mixed (aims), and the loss, whose lowest point is this mean and not the plain one: exp(x) - x - 1 with x = bold * (aim - V), straight on beyond x = TOP.
TOP = 5: with 3 a rare stroke of luck counted for too little, one in 20 or rarer (all three reviews, #440; one certain new piece and one new hole together are never rarer than 1 in 119 = e^-4.8).
Not exact: a row far away still counts a little less (c), as in learn.py, which can turn round two plans a piece apart. near and far of 1e-4 do away with that."""
import sys, math; BOLD = next((float(a[5:]) for a in sys.argv if a.startswith('bold=')), 1.35); EVEN = 'even=1' in sys.argv; TOP = next((float(a[4:]) for a in sys.argv if a.startswith('top=')), 5.0); sys.argv = [a for a in sys.argv if not a.startswith(('bold=', 'even=', 'top='))]
import jax, jax.numpy as jnp, learn as M
from jax import lax
P = M.P; PIECE = math.log(2) / BOLD if BOLD else 0
def mix(a, b): return jnp.logaddexp(jnp.log(1 - P.lam) + BOLD * a, jnp.log(P.lam) + BOLD * b) / BOLD
def aims(t, g, c):
    def back(z, x): worth, dig, dead, done, fall = x; return jnp.where(dead, fall, mix(worth, dig - g + (1 - c) * jnp.where(done, 0, z))), z
    return lax.scan(back, t['v'][-1].astype(jnp.float32), tuple(t[x] for x in ('worth', 'dig', 'dead', 'done', 'fall')), reverse=True)[1]
def cost(x): y = jnp.minimum(x, TOP); return 2 / BOLD ** 2 * (jnp.exp(y) * (1 + x - y) - x - 1)      # 2: as steep as the square for small x
def loss(w, k, aim, on): return (cost(BOLD * (aim - M.price(w, k).astype(jnp.float32))) * on).sum() / on.sum()
if BOLD: assert not (P.pure or P.stray or P.deal), 'not thought about'; M.aims, M.loss = aims, loss; M.S['bold'] = BOLD; M.S['top'] = TOP
if BOLD and EVEN: turn, save = M.turn, M.save; M.turn = lambda w, o, s, g, *a: turn(w, o, s, jnp.float32(PIECE), *a); M.save = lambda f, w, o, s, rest: save(f, w, o, s, dict(rest, g=PIECE))
if __name__ == '__main__': M.main()

"""Not registered. Against the stock player's own favourite, what does taking the wilder lock win? Usage: real_after.py research/variance/results"""
import io, contextlib, sys
with contextlib.redirect_stdout(io.StringIO()): exec(open('research/variance/real.py').read().replace("(1, '20 locks (judged)'), (0, '10 locks')", "(1, '20 locks (judged)'),"))
G = W[0] * M + W[1] * D; other = s < 0; g = 184 * len(X) / tried * len(pick) / len(X)     # such boards in a game
print(f'the favourite is the wilder lock on {np.mean(~other):.0%} of the boards; about {g:.1f} such boards a game')
print('switching to the wilder lock, log chance over all 64 boards', ci(lambda i: (other * G)[i].mean()), '; times over a game if choices never interfere', ci(lambda i: np.exp(g * (other * G)[i].mean())))
print('on the switched boards only: mean', ci(lambda i: M[i][other[i]].mean()), 'variance', ci(lambda i: D[i][other[i]].mean()))

"""after.py BATCH_RESULTS   Written after seeing the result. Reads the kept share where the value of one piece is the one that #139 measured directly in whole 100-row games."""
import contextlib, io, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace('after.py', 'kept.py')).read())
def at(x, y, v): i = max(1, min(len(x) - 1, np.searchsorted(y, v))); return x[i - 1] + (x[i] - x[i - 1]) * (v - y[i - 1]) / (y[i] - y[i - 1])
for one in (.98, 1.07, 1.16):
    t = at(T, yf, one); i = max(0, min(len(T) - 2, np.searchsorted(T, t) - 1)); w = (t - T[i]) / (T[i + 1] - T[i]); s = curve(gf, yf)[1](t)
    out = []
    for a in NAMES:
        if a == 'f': continue
        f = lambda j: kept(a, T[j], B[a], B['f'], H[a, T[j]], H['f', T[j]]); c = (1 - w) * f(i) + w * f(i + 1); out.append('%s %.2f [%.2f, %.2f]' % (a, c.mean(), *np.percentile(c, (2.5, 97.5))))
    print(f'one piece = {one}: theta {t:.2f}, speed {s:.4f} = 100 rows in {100 / s:.1f} pieces, exponent per lock {t * s - one:.4f}; kept ' + '  '.join(out))

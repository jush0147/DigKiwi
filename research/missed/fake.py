"""fake.py   What missed.py measures on made-up boards whose answer is known. Ratings, truth and noise as in #135's boards."""
import numpy as np
src = open('missed.py').read(); ns = {'np': np}; exec(src[src.index('def best'):src.index('R = [')], ns); r = np.random.default_rng(3); sd = 1.16
def trial(q, d, inside, n=480):
    out, true = [], []
    for _ in range(n):
        g = r.uniform(.8, 3, 46); t = -g + r.normal(0, .27, 46)
        if inside: t = np.append(t, -(g := r.exponential(.35, 4)) + r.normal(0, .25, 4))
        if r.random() < q: t[0] = d
        true.append(max(t.max(), 0)); a = r.normal(t, .94 / 2); k = np.argsort(-a)[:12]; b = (a[k] * 4 + r.normal(t[k] * 12, .94 * 12 ** .5)) / 16; k = k[np.argsort(-b)[:3]]
        k = k[r.normal(t[k], sd / 24 ** .5) > -.3]
        out.append(ns['slip'](np.vstack([np.zeros(240), r.normal(t[k][:, None], sd, (len(k), 240))]))[0] if len(k) else 0)
    return np.mean(out) / .532 * 100, np.mean(true) / .532 * 100
for inside in (False, True):
    for q, d in ((0, 0), (.05, .1), (.05, .3), (.1, .1), (.1, .3), (.2, .3)): m, t = np.mean([trial(q, d, inside) for _ in range(5)], 0); print(f"{'all' if inside else 'far'}: a hidden lock ahead by {d} rows on {q:.0%} of the boards: measured {m:.2f}%, true {t:.2f}%")

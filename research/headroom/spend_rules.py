"""spend_rules.py DIR OLD NEW     After the fact, on the 72 new futures of `more_futures.py`: how much each way of spending the plays saves for how many plays. `LEAST` is the smallest
hoped-for saving of a play (rows); `drop E`: every lock is played 4 at a time and leaves once it is E errors behind, as the player of the endless race."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()) as _:
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'more_futures.py')).read(); exec(src[:src.index("print(len(both)")]); exec(src[src.index('PRIOR = '):src.index('for most, cap, least')])
def drop(s, X, most, err, step=4):
    K = len(s); p = [PRIOR[slow.cls(v)] for v in s]; live = [i for i in range(K) if i == 0 or np.isfinite(X[i, 0])]; mean = np.full(K, np.inf); mean[0] = 0; plays = n = 0
    while n < most and len(live) > 1:
        n += step; plays += step * len(live)
        for i in live[1:] if live[0] == 0 else live:
            d = X[i, :n] - X[0, :n]; m = d.mean(); a, o, _, a4, o4, c, v, one = p[i]; no = (6 * 1.2 * one + ((d - m) ** 2).sum()) / (5 + n); mean[i] = a * s[i] + o + c / (v + no / n) * (m - a4 * s[i] - o4)
        b = min(live, key=lambda i: mean[i]); live = [i for i in live if i == b or i == 0 or (X[i, :n] - X[b, :n]).mean() < err * (X[i, :n] - X[b, :n]).std(ddof=1) / n ** .5]
        if b != 0 and (X[0, :n] - X[b, :n]).mean() >= err * (X[0, :n] - X[b, :n]).std(ddof=1) / n ** .5 and len(live) == 2: break
    return int(np.argmin(mean)), plays
def run(t, F):
    g, c, u = np.zeros(len(keys)), 0, 0
    for i, b in enumerate(keys):
        if b in both: j, z = F(B[b][0], E[b]); u += z; c += j > 0; x = B[b][1]; g[i] = (x[0][:len(x[j])] - x[j]).mean() if j else 0.
    return t, g, c, u / len(keys)
if __name__ == '__main__':
    from multiprocessing import Pool
    jobs = [('least', most, cap, l) for most, cap in ((36, 80), (36, 150)) for l in (1e-6, 3e-7, 1e-7, 3e-8, 1e-8, 0.)] + [('drop', most, e) for most in (36, 72) for e in (1., 1.5, 2.)]
    def one(j): return run(f'{j[1]} futures, {j[2]} plays, least {j[3]:g}', lambda s, X: spend(s, X, *j[1:])) if j[0] == 'least' else run(f'{j[1]} futures, drop {j[2]:g}', lambda s, X: drop(s, X, *j[1:]))
    with Pool(2) as P: R1 = P.map(one, jobs, 1)
    base = R1[0][1]; fmt = lambda v: f'{v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]'
    for t, g, c, u in R1: print(f'{t:36} {u:6.1f} plays a board, another lock on {100 * c / len(keys):4.1f}%, saves {fmt(say(g))}, against the first {fmt(say(g - base))}')

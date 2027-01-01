"""bias.py FILES..     How much too high does `room.py` read? Written after its result was seen; not a criterion.
Boards with a known answer and the noise of the real ones: the true gap of a lock to the player's own is M + L * (its measured gap - M), M the mean gap, and its 48
prices are that gap plus the real prices less their means, futures drawn anew and kept together over the locks of a board. L = 0: no lock is ever better except by M.
Where the made-up readings agree with the real ones, the truth is known."""
import sys, io, contextlib, os, numpy as np
here = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(os.path.join(here, 'room.py')).read().replace('os.path.abspath(__file__)', 'here + "/room.py"'), 'room', 'exec'))
rng = np.random.default_rng(3); N = len(D)
def boards(w, ref):
    B = []
    for c, r in D.values():
        i = c if ref == '#411' else 0; j = sorted((j for v, j in r if v == w), key=lambda j: j != i)
        B.append(np.array([r[w, k] for k in j]) if len(j) > 1 else None)
    return B
read = lambda B: four(np.array([parts((0, 0, 0, list(x)), 48) if x is not None else (0., 0., 0., 0.) for x in B]) * 100 / PACE).mean(0)
scale = len(D) / len(A)     # boards without a choice are in neither reading nor truth here; `room.py` counts them as nothing
for w, ref in (('trials', '#411'), ('trials', 'V2 Wide 48 Net'), ('quick', 'V2 Wide 48 Net')):
    B = boards(w, ref); gap = [x[1:].mean(1) - x[0].mean() if x is not None else np.zeros(0) for x in B]; M = np.concatenate(gap).mean()
    f = lambda x: '  '.join(f'{v * len(D) / BOARDS:+.2f}' for v in x)
    print(f'{w} plays on, over {ref}: mean gap {M:+.3f} rows; real readings of a next lock (raw, once, twice, apart): {f(read(B))}')
    for L in (0, .3, .6, .7, .8, .85, .9, .95, 1):
        T, R = [], []
        for _ in range(4):
            S = []
            for x, g in zip(B, gap):
                if x is None: S.append(None); continue
                true = np.r_[0, M + L * (g - M)]; T.append(max(0, -true.min())); e = (x - x.mean(1, keepdims=True)) * (48 / 47) ** .5; S.append(true[:, None] + e[:, rng.integers(48, size=48)])
            R.append(read(S))
        t = sum(T) / 4 / N * 100 / PACE; r = np.mean(R, 0); print(f'  L {L:.2f}: truth {t * len(D) / BOARDS:+.2f} | {f(r)} | twice less truth {(r[2] - t) * len(D) / BOARDS:+.2f}')

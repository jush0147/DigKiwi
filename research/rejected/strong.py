"""strong.py FUTURES JUDGES FILE..   Duels of a stronger player that also plays them on itself (`arena strong`). JUDGES as given there, with commas."""
import sys, numpy as np
F, names = int(sys.argv[1]), sys.argv[2].split(',')
STEP = [0, 1, 2, 3, 4, 6, 8, 12, 16]; m = len(names); X = []; B = []; locks = 0
for a, f in enumerate(sys.argv[3:]):
    last = {}
    for l in open(f):
        v = l.strip().split(',')
        if len(v) != 2 + 1 + m + 8 + 18 + 2: continue
        X.append([float(x) for x in v[2:]]); B.append((a, v[0], int(v[1]) // 90)); last[v[0]] = int(v[1])
    locks += sum(x - 60 for x in last.values())
X = np.array(X); n = len(X); often = n / locks * 3; print(f'{n} duels in {locks} locks, one in {1 / often:.2f} locks asked')
gap, judge, short, long, raw = X[:, 0], X[:, 1:1 + m], X[:, 1 + m:9 + m].reshape(n, 2, 4), X[:, 9 + m:27 + m].reshape(n, 2, 9), X[:, 27 + m:]
h = -long[:, :, 8]; g = h.mean(1); c = np.mean(h[:, 0] * h[:, 1])  # rows the second wins
ids = {b: i for i, b in enumerate(dict.fromkeys(B))}; b = np.array([ids[x] for x in B]); w = np.random.default_rng(3).multinomial(len(ids), np.ones(len(ids)) / len(ids), 2000).astype(float); size = np.bincount(b, minlength=len(ids))
def ci(x):  # whole stretches of 90 locks are drawn, since neighbours are alike
    s = w @ np.bincount(b, x, len(ids)) / (w @ size); return np.percentile(s, [2.5, 97.5])
d = (raw - long[:, :, 8]).mean(1); lo, hi = ci(d); print(f'luck taken off changes the mean difference by {-d.mean():+.4f} [{-hi:+.4f}, {-lo:+.4f}]; noise^2 of one future with luck {((raw[:, 0] - raw[:, 1])**2).mean() / 4 * F:.2f}, without {((h[:, 0] - h[:, 1])**2).mean() / 4 * F:.2f}; truth^2 {c:.3f}')
def show(name, d1, h1, d2=None, h2=None):
    """d1 is judged by h1 and d2, if given, by h2: a playout is never its own judge."""
    if d2 is None: d2, h2 = d1, h1
    k = -((d1 * h1).sum() + (d2 * h2).sum()) / ((d1**2).sum() + (d2**2).sum())
    if h1 is g: left = np.mean((-k * d1 - h[:, 0]) * (-k * d1 - h[:, 1]))
    else: left = (np.mean((-k * d1 - h1)**2) + np.mean((-k * d2 - h2)**2)) / 2 - ((h[:, 0] - h[:, 1])**2).mean() / 2
    win = (np.where(d1 < 0, h1, 0) + np.where(d2 < 0, h2, 0)) / 2; lo, hi = ci(win)
    print(f'  {name:34} explains {1 - left / c:.3f}, a said row pays {k:.2f}, other choice {(np.mean(d1 < 0) + np.mean(d2 < 0)) / 2:.3f}, wins {win.mean():+.4f} [{lo:+.4f}, {hi:+.4f}] rows a duel = {win.mean() * often / 3 * 189.41 / .528:+.2f} pieces')
    return win
own = show('its own word', gap, g)
for i, x in enumerate(names): show(x, judge[:, i], g) if not np.isnan(judge[:, i]).any() else show(x + ' (blind where it lost one)', np.where(np.isnan(judge[:, i]), gap, judge[:, i]), g)
for j in range(4): show(f'8 short ones of width 16, {j} more', short[:, :, j].mean(1), g); show('   with its own word as one more', (gap + 8 * short[:, :, j].mean(1)) / 9, g)
for j in range(9): show(f'{F // 2} of its own, {STEP[j]} more', long[:, 0, j], h[:, 1], long[:, 1, j], h[:, 0])

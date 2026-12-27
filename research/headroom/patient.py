"""How often a record comes per hour when a slower, stronger player is used only where it pays. The expected final count of a game is a random walk
(#88, #135: mean 183.2, sd 4.75, about normal far into the tail, #139). Steps of 4 locks. Every state chooses: give up, play on fast, or play on slowly."""
import numpy as np
from math import erf, sqrt
MEAN, SD = 183.2, 4.75; STEP = 6; H = .1
def solve(target, fast, slow=None, gain=0., floor=10., over=0., rule='best', sd=SD, proof=None):
    """Records an hour, the best rule. slow: seconds a lock. gain: pieces a whole game that the slow player saves."""
    n = round(target / STEP); s = sd / sqrt(n); x = np.arange(-60, 25, H); w = np.arange(-int(6 * s / H), int(6 * s / H) + 1) * H; k = np.exp(-w * w / 2 / s / s); k /= k.sum(); win = (x <= target + .5 - MEAN).astype(float)
    pad = len(w) // 2
    def ahead(V, shift): U = np.interp(x + shift, x, V, left=V[0], right=V[-1]); return np.convolve(np.pad(U, pad, mode='edge'), k, 'valid')
    def run(lam):
        V, T, P = win.copy(), np.zeros_like(x), win.copy(); S = np.zeros_like(x); use = []
        for i in reversed(range(n)):
            free = max(0., min(STEP * fast, floor - over - i * STEP * fast)) if floor > over + i * STEP * fast else 0.       # inside the least time a game takes anyway
            A = ahead(V, 0) - lam * (STEP * fast - free); opt = [np.zeros_like(x), A]; tm = [0, STEP * fast - free]; sh = [None, 0]
            if slow: opt.append(ahead(V, -gain / n) - lam * (STEP * slow - free)); tm.append(STEP * slow - free); sh.append(-gain / n)
            c = np.argmax(np.stack(opt), 0)
            if rule == 'never stop': c = np.maximum(c, 1)
            if proof is not None: c = np.where(x > proof, 0, np.where(c == 0, 1, c))                # gives up only once the target is as good as proved impossible
            pick = lambda F, add: np.select([c == 0, c == 1, c == 2], [0 * x, ahead(F, 0) + add[1], (ahead(F, sh[2]) + add[2]) if slow else 0 * x])
            T, P, S = pick(T, tm), pick(P, [0, 0, 0]), pick(S, [0, 0, tm[2] if slow else 0]); V = np.choose(np.minimum(c, len(opt) - 1), opt); use.append(c)
        z = int(np.argmin(abs(x))); return V[z], P[z], T[z] + max(floor, over), S[z], use[::-1]
    lo, hi = 0., 1e-3
    for _ in range(80):
        m = (lo + hi) / 2; v, p, t, *_ = run(m)
        if v > m * max(floor, over): lo = m
        else: hi = m
    v, p, t, sl, use = run(lo); return p / t * 3600, p, t, sl, use, x
if __name__ == '__main__':
    for target in (161, 156):
        b = solve(target, .25, rule='never stop'); a = solve(target, .25); print(f'target {target}: never giving up {b[0]:.2e} an hour; fast only, best stopping {a[0]:.2e} an hour, chance a game {a[1]:.2e}, {a[2]:.1f} s a game')
        for gain in (.85, 1.7, 2.5):
            for slow in (.25, 1, 3, 5, 8, 20):
                r = solve(target, .25, slow, gain); u = r[4]; x = r[5]; edge = [f'{x[c == 2].max() if (c == 2).any() else float("nan"):.1f}' for c in u[::len(u) // 6]]; print(f'   saves {gain:.2f} pieces at {slow:5.2f} s a lock: x{r[0] / a[0]:5.2f} records an hour, {r[2]:5.1f} s a game of which slow {r[3]:5.2f}; slow once the expected count is below mean by', edge)

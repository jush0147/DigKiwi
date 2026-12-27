"""rule.py TARGET GAIN    A player with Bound who thinks longer only while the expected final count is at most TARGET + K. How many times the records an hour, for each K. Model only."""
import sys, numpy as np, patient as dp
T, G = int(sys.argv[1]), float(sys.argv[2]); H, STEP, MEAN = dp.H, dp.STEP, dp.MEAN; n = round(T / STEP); s = dp.SD / n ** .5; x = np.arange(-60, 25, H); w = np.arange(-int(6 * s / H), int(6 * s / H) + 1) * H; k = np.exp(-w * w / 2 / s / s); k /= k.sum(); pad = len(w) // 2
def ahead(V, d): U = np.interp(x + d, x, V, left=V[0], right=V[-1]); return np.convolve(np.pad(U, pad, mode='edge'), k, 'valid')
def play(proof, slow, sec, fast=.25, floor=10.):
    P = (x <= T + .5 - MEAN).astype(float); t = np.zeros_like(x); S = np.zeros_like(x)
    for i in reversed(range(n)):
        a = lambda p: STEP * p - max(0., min(STEP * p, floor - i * STEP * fast)); m = slow(i); P, t, S = [np.where(x > proof, 0, np.where(m, ahead(F, -G / n) + u, ahead(F, 0) + v)) for F, u, v in ((P, 0, 0), (t, a(sec), a(fast)), (S, STEP * sec, 0))]
    z = int(np.argmin(abs(x))); return P[z] / (t[z] + floor) * 3600, t[z] + floor, S[z]
lo, hi = -25., 20.; none = lambda i: np.zeros(len(x), bool)
for _ in range(20): m = (lo + hi) / 2; lo, hi = (m, hi) if play(m, none, .6)[1] < 32.6 else (lo, m)
b = play(lo, none, .6); print(f'target {T}, saves {G} a game: Bound alone {b[0]:.2e} an hour, {b[1]:.1f} s a game')
for sec in (.6, 1.):
    print(f'  {sec} s a slow lock:', ', '.join(f'{name} x{r[0] / b[0]:.2f} ({r[1]:.0f} s)' for name, f in [(f'+{K}', lambda i, K=K: x <= T + K - MEAN) for K in (2, 4, 6, 8, 10, 12, 14, 16, 18, 20)] + [('always', lambda i: np.ones(len(x), bool))] for r in [play(lo, f, sec)]))

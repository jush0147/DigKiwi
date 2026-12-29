"""line.py     Should the lucky player's line (it thinks while the expected count is at most 177) follow the target? The walk of rule.py, where a lock may also be thought about for .65 s more. Thinking moves
the expected count down by D pieces a lock; D is set so that the player with the line at 177 makes 165 pieces 1.37 times as often as without, as measured in step eleven. Prints hits an hour against no thinking."""
import numpy as np, rule
from math import erf
rule.S0, rule.S1, H = .655 ** .5, .2073 ** .5, .1; x = np.arange(145, 215, H); THINK = .65; UNTIL = 151      # at 18 rows left it stops: about lock 151 x T / 183
def solve(T, D, line, bound=False, floor=10.):
    """line: a number, None for no thinking, 'best' for the best choice at every lock. bound: only games that cannot make it any more are left."""
    s = rule.S1 * (100 / T) ** .5; m = int(5 * s / H); w = np.arange(-m, m + 1) * H; k = np.exp(-w * w / 2 / s / s); k /= k.sum(); ahead = lambda V: np.convolve(np.pad(V, m, mode='edge'), k, 'valid'); shift = lambda V: np.interp(x - D, x, V)
    end = np.array([.5 * (1 + erf((T + .5 - g) / rule.S0 / 2 ** .5)) for g in x]); last = int(T * (1 - 18 / 100))
    def run(lam):
        P, t, L = end.copy(), np.zeros_like(x), []
        for n in reversed(range(T)):
            free = max(0., min(.25, floor - 2 - n / 4)); a, b = ahead(P), ahead(t) + .25 - free; c, d = shift(a), shift(b - .25 + free) + .25 - free + THINK; think = np.zeros(len(x), bool)
            if n < last and line is not None: think = (c - lam * d > a - lam * b) if line == 'best' else x <= line
            P, t = np.where(think, c, a), np.where(think, d, b); go = P > 1e-3 * end.min() if bound else P >= lam * t
            if bound: go = x < T + 6.5 * (rule.S0 ** 2 + rule.S1 ** 2 * 100 * (1 - n / T)) ** .5
            P, t = P * go, t * go; L.append(x[think & go].max() if (think & go).any() else 0)
        z = int(np.argmin(abs(x - 183.1))); return P[z], t[z] + floor, L[::-1]
    lo, hi = 0., 1.
    while hi > lo * 1.001 + 1e-30:
        mid = (lo * hi) ** .5 if lo else hi / 4; P, t, _ = run(mid); lo, hi = (mid, hi) if P > mid * t else (lo, mid)
    return run(lo)
lo, hi = 0., .1
while hi - lo > 1e-5: D = (lo + hi) / 2; lo, hi = (D, hi) if solve(165, D, 177, True)[0] / solve(165, D, None, True)[0] < 1.37 else (lo, D)
print(f'thinking moves the count by {D:.4f} pieces a lock')
for T in (156, 160, 165, 170, 175):
    none = solve(T, D, None); rate = lambda r: r[0] / r[1]; b = solve(T, D, 'best'); fixed = {l: solve(T, D, l) for l in (170, 174, 177, 180)}
    print(f'target {T}, leaving on: ' + ', '.join(f'line {l} x{rate(r) / rate(none):.3f}' for l, r in fixed.items()) + f', best x{rate(b) / rate(none):.3f} (thinks below ' + ', '.join(f'{b[2][n]:.1f} at lock {n}' for n in (32, 60, 100, 120)) + ')')

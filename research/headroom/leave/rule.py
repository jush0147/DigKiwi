"""rule.py [FLOOR]     When to leave a game: for every target and lock, the highest expected final count at which going on is still worth its time. Expected count = locks played + A + B rows + C cost, the
judge of `tail` and of the lucky player, taken as a walk without drift whose remaining variance is S0^2 + S1^2 rows, as fitted on 56 games long ago; a game that makes the target digs 100 / target rows a lock. 4 locks a second, 2 s to start, at least FLOOR (10) s a try.
Writes rule.json, prints what the model promises. No game was looked at for this."""
import json, os, sys, numpy as np
from math import erf
S0, S1 = .650, .4568; MEAN = 183.1; H = .05; PPS, START = 4., 2.; x = np.arange(150, 215, H); HERE = os.path.dirname(os.path.abspath(__file__))
def solve(T, floor=10.):
    s = S1 * (100 / T) ** .5; w = np.arange(-int(5 * s / H), int(5 * s / H) + 1) * H; k = np.exp(-w * w / 2 / s / s); k /= k.sum(); pad = len(w) // 2; ahead = lambda V: np.convolve(np.pad(V, pad, mode='edge'), k, 'valid')
    end = np.array([.5 * (1 + erf((T + .5 - g) / S0 / 2 ** .5)) for g in x])
    def run(lam):
        P, t, cut = end.copy(), np.zeros_like(x), []
        for n in reversed(range(T)):
            free = max(0., min(1 / PPS, floor - START - n / PPS)); P, t = ahead(P), ahead(t) + 1 / PPS - free; go = P >= lam * t; P, t = P * go, t * go; cut.append(float(x[go].max()) if go.any() else 0.)
        z = int(np.argmin(abs(x - MEAN))); return P[z], t[z] + max(floor, START), cut[::-1]
    lo, hi = 0., 1.
    while hi > lo * 1.0005 + 1e-30:
        m = (lo * hi) ** .5 if lo else hi / 4; P, t, cut = run(m)
        if P > m * t: lo = m
        else: hi = m
    return run(lo)
if __name__ == '__main__':
    floor = float(sys.argv[1]) if len(sys.argv) > 1 else 10.; out = {}
    for T in range(156, 176):
        P, t, cut = solve(T, floor); out[T] = [round(c, 2) for c in cut]; full = .5 * (1 + erf((T + .5 - MEAN) / (S0 ** 2 + S1 ** 2 * 100) ** .5 / 2 ** .5))
        if T in (156, 161, 165, 170, 172, 175): print(f'target {T}: keeps {P / full:.0%} of the hits, {t:.1f} s a try; leave above ' + ', '.join(f'{cut[n]:.1f} at lock {n}' for n in (24, 32, 40, 60, 80, 100, 120, 140) if n < T))
    if floor == 10: json.dump({'note': 'thresholds of the expected final count, by target, one a lock from 0', 'fit': [-8.370, 1.8660, 1.363], 'leave_above': out}, open(HERE + '/rule.json', 'w'))

"""live_odds.py     How many of N games of the lucky player at 12 starts a minute (target 165) the leaving model expects to be still going after a lock, and how many to make 165.
After the fact, not registered. The start is that of the stored games (early_start.py). The walk has no drift above 177; below it one that gives the lucky player the chance the guided simulations found
for it without leaving: 1 in 6,100 (#285's follow-up, 56 groups) or 1.39e-4 (c-165.txt, 14 groups). Holds no live record: only N and the counts of games are from play."""
import numpy as np, rule
from math import erf, exp
rule.H = .1; rule.x = np.arange(700) * .1 + 145; rule.S0, rule.S1 = .655 ** .5, .2073 ** .5; x = rule.x; T, N = 165, 9413
end = np.array([.5 * (1 + erf((T + .5 - g) / rule.S0 / 2 ** .5)) for g in x]); s = rule.S1 * (100 / T) ** .5; r = int(5 * s / .1); w = np.arange(-r, r + 1) * .1
def run(cut, drift):
    k, d = np.exp(-w * w / 2 / s / s), np.exp(-(w + drift) ** 2 / 2 / s / s); k /= k.sum(); d /= d.sum(); p = np.exp(-(x - 183.36) ** 2 / 2 / .81 ** 2); p /= p.sum(); on = []
    for n in range(T):
        if cut is not None: p = p * (x <= cut[n] + 1e-9)
        on.append(p.sum()); p = np.convolve(p * (x <= 177), d, 'same') + np.convolve(p * (x > 177), k, 'same')
    return (p * end).sum(), on
def line(floor): c = np.array(rule.solve(T, floor)[2]); c[c >= 213] = 1e9; return c
cut, ten = line(5.), line(10.)
for name, want in (('no drift', None), ('1 in 6,100', 1 / 6100), ('1.39e-4', 1.39e-4)):
    lo, hi = 0., .2 if want else 0.
    for _ in range(40):
        m = (lo + hi) / 2; lo, hi = (m, hi) if want and run(None, m)[0] < want else (lo, m)
    P, on = run(cut, hi); F = run(None, hi)[0]; e = N * P + 184 * run(ten, hi)[0] + 809 * F
    print(f'{name}: drift {hi:.4f} a lock; a game makes it 1 in {1 / P:.0f}, {P / F:.0%} of the hits kept; of {N} still going after lock ' + ', '.join(f'{n}: {N * on[n]:.0f}' for n in (20, 60, 100, 150)) + f'; hits expected in all with 184 games at 6 a minute and 809 played to the proof: {e:.2f}, none {exp(-e):.0%}')

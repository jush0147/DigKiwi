"""speed.py     Hits an hour by pieces a second, by the model of #330 (rule.py, unchanged copy): 2 s to start, at least 10 s from one start to the next, the leaving line solved anew for every speed. The player is taken to play the same at every speed.
Also the most a leaving rule could give at each speed: every hit kept, and no try longer than the floor."""
import rule, numpy as np
from math import erf
for T in (165, 160, 156):
    base = None; full = .5 * (1 + erf((T + .5 - rule.MEAN) / (rule.S0 ** 2 + rule.S1 ** 2 * 100) ** .5 / 2 ** .5))
    for pps in (4., 5., 6., 8., 10., 12.):
        rule.PPS = pps; P, t, cut = rule.solve(T); h = P / t; base = base or h
        print(f'target {T}, {pps:4.0f} PPS: x{h / base:.2f} of 4 PPS; {t:.1f} s a try, keeps {P / full:.0%}, first cut at lock {next(i for i, c in enumerate(cut) if c < 214)}; a perfect rule x{full / 10 / h:.2f} more')

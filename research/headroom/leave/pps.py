"""pps.py     Hits an hour against the speed, by the leaving model with the console's constants: 5 s between starts (12 a minute), 2 s to start. Also for a player that needs 0.1 or 0.5 pieces more on average, in case
speed costs strength. The time a lock takes is a plain 1 / PPS. Afterwards, not registered."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, rule
from concurrent.futures import ProcessPoolExecutor
def one(a):
    T, pps, mean = a; rule.H = .1; rule.x = np.arange(700) * .1 + 145; rule.S0, rule.S1 = .655 ** .5, .2073 ** .5; rule.START, rule.PPS, rule.MEAN = 2., pps, mean
    P, t, cut = rule.solve(T, 5.); return P / t, t, next(i for i, c in enumerate(cut) if c < 214)
if __name__ == '__main__':
    jobs = [(T, p, m) for T in (165, 159) for m in (183.1, 183.2, 183.6) for p in (4, 5, 6, 8)]
    with ProcessPoolExecutor(4) as ex: R = dict(zip(jobs, ex.map(one, jobs)))
    for T, p, m in jobs: h, t, c = R[T, p, m]; print(f'target {T}, mean {m}, {p} PPS: x{h / R[T, 4, 183.1][0]:.2f}; {t:.1f} s a try; first cut at lock {c}')

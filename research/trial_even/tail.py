"""tail.py FILES..    Not registered: how much more often each of the three is done within k pieces, same openings, 10,000 redraws of the openings. And how close the mean of today's Net is pinned."""
import sys, numpy as np, games
A, I, n = games.A, games.I, games.n
print('today', A[:, 0].mean().round(3), np.percentile(I @ A[:, 0] / n, [2.5, 97.5]).round(3))
for k in (168, 170, 172, 174, 175, 176, 178, 180):
    L = (A <= k).astype(float); c = I @ L; print(k, L.sum(0).astype(int), *(f'{name} {L[:, i].sum() / L[:, j].sum():.3f} [{lo:.3f}, {hi:.3f}]' for name, i, j in (('improved/today', 1, 0), ('late/improved', 2, 1)) for lo, hi in [np.percentile(c[:, i] / c[:, j], [2.5, 97.5])]))

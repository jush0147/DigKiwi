"""patient_bound.py TARGET   `patient.py` for a player who, as with Bound, gives up only when the target is as good as proved impossible."""
import sys, patient as dp
t = int(sys.argv[1]); lo, hi = -25., 20.
for _ in range(22):                                                    # the line of proof that gives games of 32.6 s, as Bound does at 161 (#95)
    m = (lo + hi) / 2; r = dp.solve(t, .25, proof=m)
    if r[2] < 32.6: lo = m
    else: hi = m
b = dp.solve(t, .25, proof=lo); a = dp.solve(t, .25); print(t, f'Bound: {b[0]:.2e}/h, {b[2]:.1f} s a game, line {lo:.1f}; best stopping {a[0]:.2e}/h')
for g in (.55, 1.1, 1.5):
    for slow in (2, 4):
        r, q = dp.solve(t, .25, slow, g, proof=lo), dp.solve(t, .25, slow, g); print(t, f'saves {g:.2f} at {slow} s a lock: with Bound x{r[0] / b[0]:.2f}, slow {r[3]:.1f} s a game; with best stopping x{q[0] / a[0]:.2f}, slow {q[3]:.1f} s')

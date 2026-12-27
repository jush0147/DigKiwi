"""lucky_after.py FILE..     After the fact, on the boards of `lucky.py`: another tilt, halves of the seeds, whether the choice needs the luck, whether the small number of futures bends the price
(the jackknife takes the bias off), how much of the gain comes from the mean and how much from the spread, and whether it rests on a few boards."""
import sys, numpy as np, lucky as L
R = L.read(sys.argv[1:]); T = 1.67
print('--- as registered'); L.study(R, T)
for t in (1.2, .6): print(f'--- tilt {t}'); L.study(R, t)
S = sorted({r[0] for r in R})
for i in (0, 1): print(f'--- half {i + 1} of the seeds'); L.study([r for r in R if S.index(r[0]) % 2 == i], T)
print('--- the choice made from costs with the luck taken off, priced with the luck in'); L.study([(a, s, [[x[0], x[0], x[2], x[3]] if len(x) == 4 else x for x in X]) for a, s, X in R], T)
print('--- both the choice and the price with the luck taken off'); L.study([(a, s, [[x[0], x[0], x[2], x[2]] if len(x) == 4 else x for x in X]) for a, s, X in R], T)
plain = L.price
def jack(x, T):
    if not T: return x.mean()
    n = len(x); w = np.exp(-T * (x - x.mean())); s = w.sum(); return n * plain(x, T) - (n - 1) * (-np.log((s - w) / (n - 1)) / T + x.mean()).mean()
L.price = jack; print('--- jackknife price'); L.study(R, T); L.price = plain
for a in (.99, .95): print(f'--- every future cheaper than the {1 - a:.0%} point of its board\'s first lock cut to it'); L.study([(q, s, [[np.maximum(x[k], np.quantile(X[0][k], 1 - a)) if len(x[k]) else x[k] for k in range(4)] for x in X]) for q, s, X in R], T)

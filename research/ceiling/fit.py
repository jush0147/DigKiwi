"""fit.py T FILE..     How much too high is `corrected twice` on boards like the real ones? Made-up boards with the real words and numbers of locks; the spread of what the word misses and the noise are set so that the readings
with 48, 24 and 12 futures come out as on the real boards. The truth of those made-up boards is known. Also: where the room sits, by the word of the best other lock and by the number of locks."""
import sys, gzip, numpy as np, cap
T = float(sys.argv[1]); col = 3 if T else 2; words, real, seeds = [], [], []
for f in sys.argv[2:]:
    for l in gzip.open(f, 'rt'):
        v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[4:]]
        if not all(len(x) == 5 for x in L): continue
        C = [(float(x[0]), np.array([float(y) for y in x[1 + col].split(',')]) / 1000) for x in L if x[1 + col]]; F = max((len(c) for _, c in C), default=0); C = [c for c in C if len(c[1]) == F]; seeds.append(v[0])
        words.append(np.array([c[0] for c in C])); real.append(np.array([c[1] for c in C]) if len(C) > 1 else None)
R = np.array([cap.parts(x, T)[:3] if x is not None else (0,) * 3 for x in real]) * 100 / cap.PACE; want = R.mean(0); four = lambda m: (8 * m[0] - 6 * m[1] + m[2]) / 3
luck = np.mean([x[0].var() for x in real if x is not None]) ** .5; pair = np.mean([(x[1:] - x[0]).var(1).mean() for x in real if x is not None]) ** .5
print(f'T {T}: read with 48, 24, 12 futures {want.round(2)}; spread of a cost {luck:.2f}, of a gap {pair:.2f} rows')
def make(noise, other, slope, r, m=3):
    P, true = [], []
    for _ in range(m):
        for w in words:
            k = len(w)
            if k < 2: P.append((0,) * 3); true.append(0.); continue
            mean = slope * w + other * r.normal(size=k) * (np.arange(k) > 0); own = noise * np.exp(.2 * r.normal(size=k)); p = mean - T * own ** 2 / 2; true.append(p[0] - p.min())
            P.append(cap.parts(mean[:, None] + max(luck ** 2 - noise ** 2, 0) ** .5 * r.normal(size=48) + own[:, None] * r.normal(size=(k, 48)), T)[:3])
    return np.mean(P, 0) * 100 / cap.PACE, np.mean(true) * 100 / cap.PACE
best = []
for noise in np.array([.8, .9, 1., 1.1]) * pair / 2 ** .5:
    for other in (.04, .07, .10, .13):
        for slope in (.8,): m, t = make(noise, other, slope, np.random.default_rng(1), 1); best.append((((m - want) ** 2).sum(), noise, other, slope, m, t))
best.sort(key=lambda x: x[0])
for d, noise, other, slope, m, t in best[:4]:
    m, t = make(noise, other, slope, np.random.default_rng(2), 2); print(f'  noise {noise:.2f}, word misses {other:.2f}: reads {m.round(2)}, corrected twice {four(m):.2f}, truth {t:.2f}, too high by {four(m) - t:+.2f}')
s, at = np.unique(seeds, return_inverse=True); W = np.random.default_rng(1).multinomial(len(s), np.ones(len(s)) / len(s), 4000); y = (8 * R[:, 0] - 6 * R[:, 1] + R[:, 2]) / 3
gap = np.array([w[1] if len(w) > 1 else 9. for w in words]); num = np.array([len(w) for w in words])
def part(name, on): a = np.bincount(at, y * on, len(s)); n = W @ np.bincount(at, minlength=len(s)); v = W @ a / n; print(f'  {name:32} {on.mean():5.1%} of boards, {(y * on).mean():+.2f} of {y.mean():.2f} [{np.percentile(v, 2.5):+.2f}, {np.percentile(v, 97.5):+.2f}]')
for lo, hi in ((0, .02), (.02, .05), (.05, .1), (.1, .2), (.2, .4), (.4, 1.01)): part(f'best other lock {lo:.2f} to {hi:.2f} rows', (gap >= lo) & (gap < hi))
for k in (2, 3, 4, 5, 6): part(f'{k} locks', num == k)

"""ceiling.py BOARDS     What would more trials be worth to the slow lucky player? Model of `price_race.py` (a prior in V2 Wide's word, two signals of the trials, their noise), learned on four fifths of
the seeds and played on the other fifth with made-up trials drawn from it. First n trials of every lock, next to what n stored trials really saved. Then the player's own way to spend, with
larger limits than it has now. TILT sets T (1.67 for targets up to 160, 1.35 for others). In lucky games, percent of the pace."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); T = float(os.environ.get('TILT', '1.67')); sys.argv = [sys.argv[0], str(T), sys.argv[1]]
import price_race as Q; from multiprocessing import Pool
def boards(f):
    P = Q.learn(np.flatnonzero(Q.at % 5 != f), True, True); return P, [i for i in np.flatnonzero(Q.at % 5 == f) if len(Q.R[i][1]) > 1]
def every(f):
    """Gain of n trials of every lock: by the model, and with the stored ones."""
    P, I = boards(f); r = np.random.default_rng(f); out = {}
    for n in (6, 12, 24, 48, 96, 192, 384, 10 ** 6):
        said = real = 0.
        for i in I:
            s, x = Q.R[i][1:]; m, t = [], []
            for v in s[1:]: b, g, W, N = P[Q.cls(v)]; m.append(b[0, 0] * v + b[1, 0]); t.append(g @ np.linalg.solve(W + N / n, g))
            z = np.array(m) + np.array(t) ** .5 * r.standard_normal((400, len(m))); said -= np.minimum(z.min(1), 0).mean()
            if n <= 48:
                c = [0.]
                for v, y in zip(s[1:], x[1:]):
                    b, g, W, N = P[Q.cls(v)]; k = min(n, len(y[0]), len(x[0][0])); a = Q.signals([y[0][:k], y[1][:k]], [x[0][0][:k], x[0][1][:k]])[0] if k else None
                    c.append(b[0, 0] * v + b[1, 0] + (g @ np.linalg.solve(W + N / k, a - b[0, 1:] * v - b[1, 1:]) if k else 0))
                j = int(np.argmin(c)); k = len(x[j][2])
                if j and k: real -= Q.soft(x[j][3], x[0][3][:k], T)[0]
        out[n] = said, real
    return out
def race(a):
    """The player's way to spend, trials made up: (gain by the model, trials) a board."""
    f, most, cap, least, step = a; P, I = boards(f); r = np.random.default_rng(100 + f); gain = used = 0.; reps = 4
    for i in I * reps:
        s = Q.R[i][1]; K = len(s); p = [P[Q.cls(v)] for v in s]; mean = np.array([0.] + [p[j][0][0, 0] * s[j] + p[j][0][1, 0] for j in range(1, K)]); L = mean.copy(); seen = [0] * K; plays = 0; true = [None]; total = [np.zeros(2) for _ in s]
        for j in range(1, K): true.append(r.multivariate_normal(np.zeros(2), p[j][2]))
        told = lambda j, n: p[j][1] @ np.linalg.solve(p[j][2] + p[j][3] / n, p[j][1]) if n else 0.
        while True:
            best = (least, 0, 0)
            for j in range(1, K):
                n = seen[j]; new = step + max(0, n + step - seen[0])
                if n + step > most or plays + new > cap: continue
                d = max(told(j, n + step) - told(j, n), 1e-12) ** .5; other = min(mean[q] for q in range(K) if q != j); w = d * Q.tail(abs(mean[j] - other) / d) / new
                if w > best[0]: best = (w, j, new)
            _, j, new = best
            if j == 0: break
            seen[j] += step; n = seen[j]; seen[0] = max(seen[0], n); plays += new; total[j] += r.multivariate_normal(step * true[j], step * p[j][3]); mean[j] = L[j] + p[j][1] @ np.linalg.solve(p[j][2] + p[j][3] / n, total[j] / n)
        gain -= min(0., mean.min()); used += plays
    return gain / reps, used / reps
if __name__ == '__main__':
    N = len(Q.R); pct = lambda v: f'{100 * v / N / Q.PACE:+.2f}%'
    with Pool(4) as p:
        E = p.map(every, range(5)); print(f'T {T}, {N} boards')
        for n in E[0]: print(f'  {n if n < 10 ** 6 else "endless":>7} trials of every lock: model {pct(sum(e[n][0] for e in E))}' + (f', the stored trials {pct(sum(e[n][1] for e in E))}' if n <= 48 else ''), flush=True)
        ways = [(48, 150, 1e-5, 6), (96, 300, 5e-6, 6), (192, 600, 2e-6, 12), (384, 1200, 1e-6, 12), (384, 1200, 3e-7, 12), (768, 4800, 1e-7, 24)]; G = p.map(race, [(f,) + w for w in ways for f in range(5)], 1)
        for q, w in enumerate(ways): g = G[5 * q:5 * q + 5]; print(f'  up to {w[0]} a lock, {w[1]} a board, stop at {w[2]:g}: {sum(x[1] for x in g) / N:5.1f} trials a board, model {pct(sum(x[0] for x in g))}', flush=True)

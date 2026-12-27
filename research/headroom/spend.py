"""spend.py DIR CAP..   Where to spend the next try. Instead of trying every lock equally often, each round goes to the lock whose next futures are most likely to change the choice, per play
(knowledge gradient), and trying ends when no lock is worth LEAST rows a play or CAP plays are used. Same numbers, folds and pricing as `slow.py`. A future of a lock costs one play, and one
more when V2 Wide's own lock has not been played in it yet."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w, slow
f = lambda z: math.exp(-z * z / 2) / 2.5066283 - z * .5 * math.erfc(z / 1.41421356)                     # what a normal with mean -z and spread one is worth above zero
def choose(s, X, P, most, step, cap, least, old=6.):
    k = len(s); c = [slow.cls(v) for v in s]; p = [0.] + [P[c[j]][0] * s[j] + P[c[j]][1] for j in range(1, k)]; t = [0.] + [P[c[j]][2] for j in range(1, k)]; q = [P[c[j]][3] for j in range(k)]; m, n, v1, own, plays = p[:], [0] * k, q[:], 0, 0
    while True:
        best, at = least, None; order = sorted(range(k), key=lambda j: m[j])
        for j in range(1, k):
            if n[j] + step > most: continue
            cost = step + max(0, n[j] + step - own)
            if plays + cost > cap: continue
            e0 = t[j] * v1[j] / (n[j] * t[j] + v1[j]); e1 = t[j] * v1[j] / ((n[j] + step) * t[j] + v1[j]); d = math.sqrt(max(e0 - e1, 1e-12)); other = m[order[0]] if order[0] != j else m[order[1]]; u = d * f(abs(m[j] - other) / d) / cost
            if u > best: best, at, pay = u, j, cost
        if at is None: return order[0], plays
        n[at] += step; own = max(own, n[at]); plays += pay; d = X[at][:n[at]] - X[0][:n[at]]; a = d.mean(); v1[at] = (old * q[at] + ((d - a) ** 2).sum()) / (old + n[at] - 1); m[at] = (p[at] * v1[at] / n[at] + a * t[at]) / (v1[at] / n[at] + t[at])
if __name__ == '__main__':
    S = sys.argv[1].rstrip('/') + '/'; B = w.measured(S + 'main.csv'); keys = list(B); at, k, R = w.weigh([b[0] for b in keys], 4000); fold = at % 5; Q = [slow.prior(B, keys, np.flatnonzero(fold != f)) for f in range(5)]; step = int(os.environ.get('STEP', 4))
    for cap in map(int, sys.argv[2:]):
        for least in map(float, os.environ.get('LEAST', '0.0001').split(',')):
            g, n, c = np.zeros(len(keys)), 0, 0
            for quarter in range(4):
                out = np.arange(48) % 4 == quarter
                for i, b in enumerate(keys):
                    s, x = B[b]; full = [j for j in range(len(s)) if len(x[j]) == 48]
                    if len(full) < 2: continue
                    j, u = choose([s[j] for j in full], [x[j][~out] for j in full], Q[fold[i]], 36, step, cap, least); j = full[j]; n += u; c += j > 0
                    if j: g[i] += (x[0][out] - x[j][out]).mean() / 4
            v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; print(f'at most {cap} plays, by {step}, worth {least}: saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], another lock on {c / 4 / len(keys) * 100:.1f}%, {n / 4 / len(keys):.1f} plays a board', flush=True)

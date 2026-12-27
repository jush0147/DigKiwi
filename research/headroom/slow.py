"""slow.py DIR [cost]   A player who may stop trying a lock out early: what it saves on the measured boards, and how many futures it plays. The gap of a lock to V2 Wide's own
is taken as normal around a line in V2 Wide's word, by class of the word; every future tried is one noisy look at it. Learned on four fifths of the walks, used on the rest.
The futures of the benchmark are split in quarters: three to choose by, one to price what was chosen."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
CUT = (.1, .4); cls = lambda s: int(np.searchsorted(CUT, s, 'right'))
def prior(B, keys, use):
    """By class: slope and offset of the line, the spread of the true gaps around it, the noise of one future."""
    P = []
    for c in range(3):
        z = [(s[j], (x[j] - x[0]).mean(), (x[j] - x[0]).var(ddof=1)) for i in use for s, x in [B[keys[i]]] for j in range(1, len(s)) if cls(s[j]) == c and len(x[j]) == 48]; z = np.array(z)
        L = np.polyfit(z[:, 0], z[:, 1], 1); r = z[:, 1] - np.polyval(L, z[:, 0]); P.append((L[0], L[1], max((r ** 2 - z[:, 2] / 48).mean(), 1e-4), z[:, 2].mean()))
    return P
def choose(s, X, P, most, step, sure, old=6., cap=1e9):
    """Which lock, and how many plays it took. X: cost of every lock in the futures to choose by. After each `step` futures a lock goes when the best is ahead of it by `sure` errors."""
    k = len(s); live = list(range(k)); n = 0; plays = 0; p = np.array([0.] + [P[cls(v)][0] * v + P[cls(v)][1] for v in s[1:]]); t = np.array([0.] + [P[cls(v)][2] for v in s[1:]]); q = np.array([1.] + [P[cls(v)][3] for v in s[1:]]); m, e = p.copy(), np.sqrt(t)
    while len(live) > 1 and n < most and plays + step * len(live) <= cap:
        n += step; plays += step * len(live)
        for j in live[1:] if live[0] == 0 else live:
            d = X[j][:n] - X[0][:n]; v = (old * q[j] + ((d - d.mean()) ** 2).sum()) / (old + n - 1) / n; m[j] = (p[j] * v + d.mean() * t[j]) / (v + t[j]); e[j] = np.sqrt(v * t[j] / (v + t[j]))
        b = min(live, key=lambda j: m[j]); live = [0] + [j for j in live if j and (j == b or m[j] - m[b] <= sure * np.hypot(e[j], e[b]))]
        if b == 0 and len(live) == 1: break
        if b and m[0] - m[b] > sure * e[b] and len(live) == 2: break                           # V2 Wide's own is out, and nothing else is left
    return min(live, key=lambda j: m[j]), plays
if __name__ == '__main__':
    S = sys.argv[1].rstrip('/') + '/'; B = w.measured(S + 'main.csv'); keys = list(B); at, k, R = w.weigh([b[0] for b in keys], 4000); fold = at % 5
    if len(sys.argv) > 2: [print(' '.join(f'{v:.4f}' for v in x)) for x in prior(B, keys, np.arange(len(keys)))]; sys.exit()
    Q = [prior(B, keys, np.flatnonzero(fold != f)) for f in range(5)]; print('all boards:', [[round(float(v), 4) for v in x] for x in prior(B, keys, np.arange(len(keys)))])
    caps = [int(x) for x in os.environ.get('CAPS', '').split(',') if x]                          # with CAPS: at most so many plays a board, as a clock would allow
    for most, step, sure, cap in [(36, 4, 1.5, c) for c in caps] or [(*x, 1e9) for x in ((12, 12, 99), (36, 36, 99), (36, 6, 3), (36, 6, 2), (36, 6, 1.5), (36, 6, 1), (24, 6, 1.5), (36, 4, 1.5))]:
        g, n, c = np.zeros(len(keys)), 0, 0
        for quarter in range(4):
            out = np.arange(48) % 4 == quarter
            for i, b in enumerate(keys):
                s, x = B[b]; full = [j for j in range(len(s)) if len(x[j]) == 48]                # a lock given up after twelve futures is left out, and its twelve counted
                if len(s) < 2: continue
                n += 12 * (len(s) - len(full)) * (most >= 12) * (not caps)
                if len(full) < 2: n += 12 * (not caps); continue
                j, u = choose([s[j] for j in full], [x[j][~out] for j in full], Q[fold[i]], most, step, sure, cap=cap); j = full[j]; n += u; c += j > 0
                if j: g[i] += (x[0][out] - x[j][out]).mean() / 4
        v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; print((f'at most {cap} plays: ' if caps else '') + f'at most {most}, by {step}, sure {sure}: saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], another lock on {c / 4 / len(keys) * 100:.1f}%, {n / 4 / len(keys):.1f} plays a board')

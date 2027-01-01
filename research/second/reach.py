"""reach.py FILES..     How much of the room can a player get that tries its locks out n times? Written after the result of `room.py`; not a criterion.
The lock is chosen on n of the 48 futures, played on by the quick follower or by the player of #411, together with V2 Wide's own word: the gap of a lock to the player's
own is a multiple of its word before the trials (less a constant for the lock that #411 takes, in the second table), spread t2 around it, and a
trial has the noise s2, all fitted on the other half of the walks. It is priced on the other futures with the
player of #411 playing on. Without trials (n = 0) the word alone chooses. 95% by whole walks."""
import sys, io, contextlib, os, gzip, numpy as np
here = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(os.path.join(here, 'room.py')).read().replace('os.path.abspath(__file__)', 'here + "/room.py"'), 'room', 'exec'))
WORD = {}
for l in gzip.open(os.path.join(here, 'boards-all.tsv.gz'), 'rt'): p = l.rstrip('\n').split('\t'); WORD[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]
keys = list(D); half = np.random.default_rng(7).integers(2, size=len(K))[at]; rng = np.random.default_rng(11)
G = {}                                                      # gaps to the player's own lock: word, and 48 futures a follower
for w in 'quick', 'trials': G[w] = [(np.array([(WORD[k][j] - WORD[k][0]) for j in sorted(j for v, j in D[k][1] if v == w and j)]), np.array([D[k][1][w, j] - D[k][1][w, 0] for j in sorted(j for v, j in D[k][1] if v == w and j)]).reshape(-1, 48), sorted(j for v, j in D[k][1] if v == w and j)) for k in keys]
C = {w: [np.array([float(j == D[k][0]) for j in g[2]]) for k, g in zip(keys, G[w])] for w in G}    # the lock of #411
def fit2(w, h, two):
    x = np.concatenate([np.stack([g[0], c * two], 1) for g, c, a in zip(G[w], C[w], half) if a != h]); y = np.concatenate([g[1] for g, a in zip(G[w], half) if a != h]); m = y.mean(1); s2 = y.var(1, ddof=1).mean(); L = np.linalg.lstsq(x, m, rcond=None)[0]
    return L, max(((m - x @ L) ** 2).mean() - s2 / 48, 1e-6), s2
F = {(w, h, t): fit2(w, h, t) for w in G for h in (0, 1) for t in (0, 1)}
for w in G: print(f'{w}: gap = {F[w, 0, 1][0][0]:.2f} word {F[w, 0, 1][0][1]:+.3f} rows if #411 takes the lock, true spread around it {F[w, 0, 1][1] ** .5:.3f} rows, noise of one trial {F[w, 0, 1][2] ** .5:.2f}, so a trial is worth {F[w, 0, 1][2] / F[w, 0, 1][1]:.0f} for half the truth')
price = [g[1] for g in G['trials']]
base = np.array([0. if not D[k][0] else -price[i][G['trials'][i][2].index(D[k][0])].mean() for i, k in enumerate(keys)]) * 100 / PACE
print('the lock of #411 saves', ci(base), 'over V2 Wide 48 Net')
for two in 0, 1:
    print('\nchoosing from', 'the word of V2 Wide and the trials' if not two else 'the word, the lock of #411 and the trials')
    for w in 'quick', 'trials':
        for n in (0, 4, 8, 16, 24, 36):
            out = np.zeros(len(keys)); R = 1 if n == 0 else 24; moved = 0
            for _ in range(R):
                p = rng.permutation(48); a, b = p[:n], p[n:]
                for i, (x, y, _j) in enumerate(G[w]):
                    if not len(x): continue
                    L, t2, s2 = F[w, half[i], two]; m = L[0] * x + L[1] * C[w][i] * two
                    if n: m = m + t2 / (t2 + s2 / n) * (y[:, a].mean(1) - m)
                    j = int(np.argmin(m))
                    if m[j] < 0: out[i] -= price[i][j, b].mean() / R; moved += 1 / R
            print(f'{w:6} {n:2} trials a lock: another lock on {100 * moved / BOARDS:4.1f}% of the boards, saves', ci(out * 100 / PACE), '; over #411', ci(out * 100 / PACE - base))

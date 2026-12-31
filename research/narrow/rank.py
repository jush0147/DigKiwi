"""rank.py W H K M free|bag [quick] : what a board must remember.
Two families that replace the exact value (board x situation) and are then played greedily:
  numbers: one number a board plus r products of a board number and a situation number (best r by singular values)
  sums:    one number a board plus a table for each listed part of the situation (hole, Hold, pieces), nothing joint."""
import subprocess, sys, os, itertools, numpy as np
W, H, K, M = map(int, sys.argv[1:5]); bag = sys.argv[5] == 'bag'
D = os.environ.get('TMP_DIR', '/tmp/claude-0/s/233173974209/scratchpad/nv'); os.makedirs(D, exist_ok=True)
t = f'{D}/{W}{H}{K}{M}{sys.argv[5]}'
F = ['-O3', '-march=native', '-ffast-math', '-std=c++20', '-fopenmp', f'-DW={W}', f'-DH={H}', f'-DK={K}', f'-DM={M}'] + ['-DBAG'] * bag
for p in ('solve', 'play'): subprocess.run(['g++', *F, p + '.cpp', '-o', f'{t}.{p}'], check=True, capture_output=True)
if not os.path.exists(t + '.v'): subprocess.run([t + '.solve', 'shapes.txt', '400', t + '.v'], check=True, capture_output=True)
STEPS = os.environ.get('STEPS', '8000000')
def play(guess=None, seed='1'):
    r = subprocess.run([t + '.play', 'shapes.txt', t + '.v', STEPS, seed] + ([guess] if guess else []), check=True, capture_output=True)
    x = r.stderr.split(); return float(x[1]), float(x[2]), float(x[4]), float(x[7]), float(x[9]), float(x[11]), np.frombuffer(r.stdout, np.uint32)
base = play(); n = len(base[6]) // 2; left, offered = base[6][:n].astype(float), base[6][n:].astype(float)
gain = base[2] - 5 * base[3]
A = np.memmap(t + '.v', np.float32, 'r').reshape(n, -1)
# situations in order: g1..gM, Hold, queue
queues = [((), 127)] if not bag else [((), r) for r in range(1, 128)]
for k in range(1, K):
    queues = sorted({(q + (p,), (r ^ 1 << p or 127) if bag else 127) for q, r in queues for p in range(7) if r >> p & 1})
parts = {}
S = [(*g, h, *q, r) for g in itertools.product(range(W), repeat=M) for h in range(7) for q, r in queues]
S = np.array(S); assert len(S) == A.shape[1], (len(S), A.shape)
ok = np.ones(len(S), bool)
for i in range(1, M): ok &= S[:, i] != S[:, i - 1]
name = [f'hole{i+1}' for i in range(M)] + ['Hold'] + [f'next{i+1}' for i in range(K - 1)] + ['bag']
print(f'# W {W} H {H} K {K} M {M} {sys.argv[5]}: {n} boards, {ok.sum()} situations, {gain:.4f} digs a piece, {1/gain:.4f} pieces a hole, emptied {base[3]:.1e}, rows {base[4]:.2f}, empty cells {base[5]:.2f}, boards for 99% of play {np.searchsorted(np.cumsum(np.sort(left)[::-1]), .99*left.sum())}', flush=True)
use = np.nonzero(offered)[0]; w = offered[use] / offered.sum()
X = np.asarray(A[use][:, ok], np.float64); mu = w @ X; Y = X - mu; one = Y.mean(1); Y -= one[:, None]
C = (Y * w[:, None]).T @ Y / Y.shape[1]
e, V = np.linalg.eigh(C); e, V = e[::-1], V[:, ::-1]
tot = w @ one**2; print(f'# variance between boards: one number {tot:.4f}, rest {e.sum():.4f}. Share of the rest in the first products:', np.round(np.cumsum(e)[:12] / e.sum(), 3), flush=True)
np.savez(t + '.svd.npz', use=use, w=w, one=one, V=V[:, :40], e=e, mu=mu, S=S[ok])
print('model,moves looked ahead,numbers a board,share of variance,loss,se,pieces a hole,share of the gap closed')
zero = None
def test(label, P, count, share):
    """P: orthonormal columns over the allowed situations, the constant left out."""
    global zero
    G = np.zeros(A.shape, np.float32)
    for i in range(0, n, 20000):
        Z = np.asarray(A[i:i + 20000][:, ok], np.float64) - mu; m = Z.mean(1, keepdims=True); Z -= m
        G[i:i + 20000][:, ok] = mu + m + (Z @ P) @ P.T
    G.tofile(t + '.g'); depth = 0
    for d in DEPTHS:
        if d > depth: subprocess.run([t + '.solve', 'shapes.txt', str(d - depth), t + '.g'], check=True, capture_output=True, env={**os.environ, 'START': t + '.g'}); depth = d
        x = play(t + '.g'); cost = 1 / (gain - x[0]) if gain > x[0] else float('inf')
        if zero is None: zero = x[0]
        print(f'{label},{d},{count},{share:.3f},{x[0]:.6f},{x[1]:.6f},{cost:.4f},{1 - x[0] / zero:.4f}', flush=True)
DEPTHS = [0, 1, 2, 4, 6] if len(sys.argv) > 6 else [0]
for r in [0, 1, 2, 3, 5, 7, 10, 15, 20, 30]: test(f'products', V[:, :r], r + 1, e[:r].sum() / e.sum())
def columns(groups):
    cols = []
    for g in groups:
        key = S[ok][:, [name.index(x) for x in g]]; _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
        cols.append(np.eye(inv.max() + 1)[inv])
    Z = np.hstack(cols); Z = Z - Z.mean(0); u, s, _ = np.linalg.svd(Z, full_matrices=False); return u[:, s > 1e-8 * s[0]]
hs, ps = tuple(x for x in name if x[:4] == 'hole'), tuple(['Hold'] + [x for x in name if x[:4] == 'next'] + ['bag'] * bag)
sums = [[('hole1',)], [('Hold',)], [hs], [ps], [(x,) for x in hs + ps], [hs, ps], [('hole1',), ps] , [hs + ('Hold',), ps], [(x, y) for x, y in itertools.combinations(hs + ps, 2)]]
if K > 1: sums.append([hs + ('Hold',), hs + ('next1',)])
done = set()
for g in sums:
    label = '+'.join('*'.join(x) for x in g)
    if label in done or len(g) == 0: continue
    done.add(label); P = columns(g); test(label.replace(',', ' '), P, P.shape[1] + 1, np.trace(P.T @ C @ P) / e.sum())
os.remove(t + '.g')

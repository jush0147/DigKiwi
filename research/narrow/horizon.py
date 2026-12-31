"""horizon.py W H K M free|bag DEPTHS : loss of greedy play when a crude value is preceded by exact look-ahead."""
import sys, os, subprocess, numpy as np
sys.argv, extra = sys.argv[:6], sys.argv[6]
src = open('rank.py').read().split("zero = None")[0].replace("print('model", "0 and print('model")
exec(src)
zero = None
def go(label, make):
    for i in range(0, n, 20000): pass
    G = make(); G.tofile(t + '.g'); depth = 0
    for d in map(int, extra.split(',')):
        if d > depth: subprocess.run([t + '.solve', 'shapes.txt', str(d - depth), t + '.g'], check=True, capture_output=True, env={**os.environ, 'START': t + '.g'}); depth = d
        x = play(t + '.g'); cost = 1 / (gain - x[0]) if gain > x[0] else float('inf')
        print(f'{sys.argv[5]},{W},{H},{K},{M},{label},{d},{x[0]:.7f},{x[1]:.7f},{cost:.4f},{x[0]/gain:.6f}', flush=True)
def fill(P):
    G = np.zeros(A.shape, np.float32)
    for i in range(0, n, 20000):
        Z = np.asarray(A[i:i + 20000][:, ok], np.float64) - mu; m = Z.mean(1, keepdims=True); Z -= m
        G[i:i + 20000][:, ok] = mu + m + ((Z @ P) @ P.T if P is not None else 0)
    return G
def cells():
    z = np.zeros(n); at = 0; base = 2**W - 2
    for h in range(H + 1):
        k = np.arange(base**h); s = np.zeros(len(k))
        for _ in range(h): s += np.array([bin(x + 1).count('1') for x in range(base)])[k % base]; k = k // base
        z[at:at + len(k)] = s; at += len(k)
    return np.repeat((-z * gain / 4)[:, None], A.shape[1], 1).astype(np.float32)
go('nothing', lambda: np.zeros(A.shape, np.float32))
go('cells', cells)
go('one number', lambda: fill(None))
os.remove(t + '.g')

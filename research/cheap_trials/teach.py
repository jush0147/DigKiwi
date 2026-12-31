"""teach.py OUT H1 H2 STEPS DUMP..   Teaches a small network the words of the shipped one (`net.bin`) on boards met while trying locks out. Records of 20 bytes: board u64, Hold, unseen
bag, four hole columns (10 unseen), two spare, value f32. 118 bits in, H1 clipped to 0..1, H2 rectified, one out. Every tenth stretch of the dumps is kept for the test. OUT: H1, H2 (u32),
then weights input by input, biases, layer by layer (f32)."""
import sys, time, numpy as np, jax, jax.numpy as jnp
T = np.dtype([('cap', '<u8'), ('hand', 'u1'), ('bag', 'u1'), ('h', 'u1', 4), ('x', 'u1', 2), ('v', '<f4')]); out, H1, H2, steps = sys.argv[1], *map(int, sys.argv[2:5])
D = np.concatenate([np.fromfile(f, T, count=__import__('os').path.getsize(f) // 20) for f in sys.argv[5:]]); D['cap'] &= (1 << 60) - 1; test = np.arange(len(D)) // 200000 % 10 == 9; A, B = D[~test], D[test][::7]
def bits(d):
    x = np.zeros((len(d), 118), np.float32); x[:, :64] = np.unpackbits(d['cap'].copy().view('u1').reshape(-1, 8), axis=1, bitorder='little'); x[:, 60:] = 0; r = np.arange(len(d))
    for i in range(4): x[r, 60 + 11 * i + d['h'][:, i]] = 1
    x[r, 104 + d['hand']] = 1; x[:, 111:] = np.unpackbits(d['bag'][:, None], axis=1, bitorder='little')[:, :7]; return x
rng = np.random.default_rng(1); k = lambda a, b, s: jnp.asarray(rng.normal(0, s / a ** .5, (a, b)), jnp.float32)
P = [k(118, H1, .6), jnp.full(H1, .3), k(H1, H2, 1.), jnp.zeros(H2), k(H2, 1, 1.), jnp.float32(D['v'].mean())]
f = lambda P, x: (jax.nn.relu(jnp.clip(x @ P[0] + P[1], 0, 1) @ P[2] + P[3]) @ P[4])[:, 0] + P[5]
loss = lambda P, x, y: ((f(P, x) - y) ** 2).mean()
@jax.jit
def step(P, m, v, x, y, lr, t):
    g = jax.grad(loss)(P, x, y); m = [.9 * a + .1 * b for a, b in zip(m, g)]; v = [.999 * a + .001 * b * b for a, b in zip(v, g)]
    return [p - lr * (a / (1 - .9 ** t)) / (jnp.sqrt(b / (1 - .999 ** t)) + 1e-8) for p, a, b in zip(P, m, v)], m, v
m = [p * 0 for p in P]; v = [p * 0 for p in P]; X = bits(B); Y = B['v']; F = jax.jit(f); told = lambda P: np.concatenate([np.asarray(F(P, X[i:i + 8192])) for i in range(0, len(X) // 8192 * 8192, 8192)]); t0 = time.time()
print(len(A), 'boards to learn from,', len(B), 'to test; spread of the words', Y.std(), flush=True); from math import cos, pi
for t in range(1, steps + 1):
    i = rng.integers(0, len(A), 4096); d = A[i]; P, m, v = step(P, m, v, bits(d), d['v'], 2e-3 * (.5 + .5 * cos(pi * t / steps)) + 1e-6, float(t))
    if t % (steps // 8) == 0: e = told(P) - Y[:len(X) // 8192 * 8192]; print(t, f'error {e.std():.4f} rows, off by {e.mean():+.4f}, {time.time() - t0:.0f} s', flush=True)
with open(out, 'wb') as o: np.array([H1, H2], '<u4').tofile(o); [np.asarray(p, '<f4').tofile(o) for p in P]

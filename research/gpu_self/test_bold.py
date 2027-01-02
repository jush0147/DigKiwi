"""test_bold.py     The parts of bold.py against what they should be: the lowest point of the loss, the mixing of later results, and bold=0 being learn.py."""
import sys; sys.argv = ['x', '/tmp/x', 'race=10', 'places=112', 'rounds=0', 'tall=17', 'mirror=0', 'soon=101']
import numpy as np, jax, jax.numpy as jnp, bold as B, learn as M
T = B.BOLD; rng = np.random.default_rng(1); ok = True
def say(name, a, b, tol): global ok; good = abs(a - b) <= tol; ok &= good; print(f"{'ok ' if good else 'BAD'} {name}: {a:.4f} against {b:.4f}")
# 1. one number learned from many noisy ones, by plain descent on the loss
for sd in (0.3, 0.6, 0.9):
    x = jnp.array(rng.normal(0, sd, 400000), jnp.float32); v = 0.0; g = jax.jit(jax.grad(lambda v: B.cost(T * (x - v)).mean()))
    for _ in range(300): v = v - 0.2 * g(v)
    say(f'lowest point of the loss, noise {sd} rows', float(v), float(np.log(np.exp(T * np.asarray(x, np.float64)).mean()) / T), 0.03 if sd > 0.8 else 0.01)
for p, y in ((0.01, 5.0), (1 / 34, 5.0), (1 / 119, 4.0)):                       # the examples of Astra 2 and Astra 1 (#440): something good that is rare
    v = 0.0; g = jax.jit(jax.grad(lambda v: (1 - p) * B.cost(-T * v) + p * B.cost(T * (y - v))))
    for _ in range(4000): v = v - 0.05 * g(v)
    say(f'{y} rows once in {1 / p:.0f}', float(v), float(np.log(1 - p + p * np.exp(T * y)) / T), 0.01)
say('points for a piece less', float(np.exp(T * B.PIECE)), 2, 1e-6)
# 2. the mean of the mixed aims, in points, is the mix of the means: a chain of five locks with known digs
n = 200000; c = 0.0; g = 0.5; dig = rng.integers(0, 2, (6, n)); w = rng.normal(0, 0.4, (6, n)); v = rng.normal(0, 0.4, (6, n)); dead = np.zeros((6, n), bool); done = np.zeros((6, n), bool); done[3, :50] = True; dead[4, 50:90] = True
t = {k: jnp.array(x, jnp.float32 if x.dtype == float else None) for k, x in dict(v=v, worth=w, dig=dig, dead=dead, done=done, fall=np.full((6, n), -g / 0.005)).items()}; out = np.asarray(B.aims(t, g, c), np.float64)
z = np.exp(T * v[-1]); lam = B.P.lam
for i in range(5, -1, -1):
    say(f'aim after lock {i}', float(np.exp(T * np.asarray(out[i])).mean()), float(z.mean()), 2e-3 * z.mean()); real = np.exp(T * (dig[i] - g)) * np.where(done[i], 1, z); z = np.where(dead[i], np.exp(T * -g / 0.005), (1 - lam) * np.exp(T * w[i]) + lam * real)
# 3. small bold: the same as learn.py
B.BOLD = 1e-3; a = np.asarray(B.aims(t, g, c)); m = np.asarray([x for x in [__import__('importlib').reload(M).aims(dict(t, off=jnp.zeros((6, n), bool)), g, c)]][0]); keep = np.abs(m).max(0) < 50; say('no boldness, aims, largest difference', float(np.abs(a - m)[:, keep].max()), 0, 5e-3)
B.BOLD = 0.03; x = jnp.linspace(-2, 2, 9); say('hardly any boldness, loss against the square plus the cube it should have', float(jnp.abs(B.cost(B.BOLD * x) - x ** 2 - B.BOLD * x ** 3 / 3).max()), 0, 0.02)      # 32 bits are too few for less
print('all good' if ok else 'SOMETHING IS WRONG'); sys.exit(not ok)

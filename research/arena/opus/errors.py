"""errors.py FILE.. [--fake SD]   How wrong are the network and the formulas about the boards that a search chooses from?
Lines come from `arena errors`: thread, decision, the network's cost, each formula's, the cost paid in each half of the futures.
For two boards of one decision, d = said difference and p1, p2 = paid differences in the halves. The halves are independent, so the mean
of (d - p1)(d - p2) is the squared error of d without the noise of the futures. Half of it is the squared error of one board,
which is what NOISE adds. The price of an error comes from noise.txt: pieces = 73 x error squared, width 16."""
import sys, itertools, numpy as np
NAMES = ['network', 'opus_d', 'opus_e', 'opus_words', 'plain']; PRICE = 73.
a = sys.argv[1:]; fake = float(a.pop(a.index('--fake') + 1)) if '--fake' in a else None; a = [x for x in a if x != '--fake']
bags = a.pop(a.index('--boards') + 1) if '--boards' in a else None; a = [x for x in a if x != '--boards']
G = {}
for f in a:
    for l in open(f):
        v = l.split(',')
        if len(v) == 2 + len(NAMES) + 2: G.setdefault((f, v[0], v[1]), []).append([float(x) for x in v[2:]])
if bags:
    # Before the bag was fixed, one decision in seven (one piece left in the bag) was asked with a bag that a search never sees. Those go.
    one = {(l.split(',')[0], l.split(',')[1]) for l in open(bags) if bin(int(float(l.split(',')[5]))).count('1') == 1}
    before = len(G); G = {k: g for k, g in G.items() if k[1:] not in one}; print(before - len(G), 'decisions with one piece left in the bag taken out')
G = np.array([g for g in G.values() if len(g) == 4]); n = len(G); rng = np.random.default_rng(3)
if fake is not None:
    # The truth is the network, the futures are as noisy as the real ones, and the network's saying gets an error of a known size.
    noise = (G[:, :, -1] - G[:, :, -2]); noise -= noise.mean(1, keepdims=True); s = noise.std() / 2 ** .5; t = G[:, :, 0].copy()
    G[:, :, -2] = t + rng.normal(0, s, t.shape); G[:, :, -1] = t + rng.normal(0, s, t.shape); G[:, :, 0] = t + rng.normal(0, fake, t.shape)
P = list(itertools.combinations(range(4), 2)); D = np.stack([G[:, i] - G[:, j] for i, j in P], 1); p1, p2 = D[..., -2], D[..., -1]
near = np.abs((G[:, :, 0] - G[:, :, 0].min(1, keepdims=True))[:, [i for i, _ in P]] + (G[:, :, 0] - G[:, :, 0].min(1, keepdims=True))[:, [j for _, j in P]]) < 1.5
I = rng.integers(0, n, (2000, n))
def ratio(x, w):
    x, w = (x * w).sum(1), w.sum(1); b = x[I].sum(1) / w[I].sum(1); return x.sum() / w.sum(), np.percentile(b, 2.5), np.percentile(b, 97.5)
print(f'{n} decisions, spread of the paid differences between halves {(p1 - p2).std():.3f} rows')
for title, w in (('all pairs', np.ones_like(p1)), ('pairs that the network finds close to its best', near.astype(float))):
    print(title, int(w.sum()))
    m = ratio(p1 * p2, w); print(f'   true differences between boards: {max(m[0], 0) ** .5:.3f} rows')
    for k, name in enumerate(NAMES):
        d = D[..., k]; e = [x / 2 for x in ratio((d - p1) * (d - p2), w)]; slope = ratio(d * (p1 + p2) / 2, w)[0] / ratio(d * d, w)[0]; to = ratio((d - D[..., 0]) ** 2, w)[0] / 2
        print(f'   {name:10} squared error {e[0]:.4f} [{e[1]:.4f}, {e[2]:.4f}], {max(e[0], 0) ** .5:.3f} rows, worth {PRICE * e[0]:.1f} [{PRICE * e[1]:.1f}, {PRICE * e[2]:.1f}] pieces per 100 rows; a said row is {slope:.2f} paid; away from the network {to ** .5:.3f}')

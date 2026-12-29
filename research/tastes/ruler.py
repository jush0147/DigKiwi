"""ruler.py FILE..     The check of the ruler as one difference for every taste (loss by single boards minus loss by the walks; walks resampled whole), and the room of all eight tastes together."""
import sys; sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'); from grade import *
B = load(sys.argv[1:]); rng = np.random.default_rng(5); N = 20000; Z = []
def walks(bs):
    W = {}
    for b in bs: W.setdefault(b['walk'], []).append(b)
    f = lambda v: max(v, key=lambda b: b['locks'])
    return np.array([[f(v)['fair'], f(v)['locks'], sum((b['cost'][b['pick']] - b['cost'][0]).mean() if b['pick'] > 0 else 0. for b in v), len(v)] for v in W.values()])
P = walks(B[('plain', 0.)]); wp = rng.multinomial(len(P), np.ones(len(P)) / len(P), N) @ P; p0 = P[:, 0].sum() / P[:, 1].sum(); pp = wp[:, 0] / wp[:, 1]
for k, bs in sorted(B.items()):
    if k[0] == 'plain': continue
    A = walks(bs); w = rng.multinomial(len(A), np.ones(len(A)) / len(A), N) @ A; f = lambda s, q: 100 * (s[..., 2] / s[..., 3] / PACE + s[..., 0] / s[..., 1] / q - 1)
    d, D = f(A.sum(0), p0), f(w, pp); Z.append(d / D.std()); print(f'{k[0]:7s} single minus walk {d:+.2f} [{np.percentile(D, 2.5):+.2f}, {np.percentile(D, 97.5):+.2f}]  z {Z[-1]:+.2f}')
print('sum of squares', round(sum(z * z for z in Z), 1), 'of 8, 5% point 15.5; mean z', round(np.mean(Z), 2))
R = {k: np.array([room(b['cost']) if len(b['cost']) > 1 else (0,) * 3 for b in bs]) * 100 / PACE for k, bs in B.items()}; y = {k: (8 * r[:, 0] - 6 * r[:, 1] + r[:, 2]) / 3 for k, r in R.items()}
a = np.concatenate([y[k] for k in y if k[0] != 'plain']); n = [(k, b['walk']) for k, bs in sorted(B.items(), key=lambda x: list(y).index(x[0])) if k[0] != 'plain' for b in bs]; m = Walks(n).mean(a); print('all eight together', say(a.mean(), m)); print({k[0]: [round(x, 2) for x in r.mean(0)] for k, r in R.items()})

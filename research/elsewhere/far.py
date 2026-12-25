"""far.py BATCH_RESULTS   The loss by one lock on boards that a far-seeing walker reached, against the player's own boards. Written before the data."""
import sys, os
here = os.path.dirname(os.path.abspath(__file__)); src = open(here + '/../newton/slips.py').read().split('rates = {}')[0]
RATE = dict(a=100 / 197.19, c=100 / 192.70, f=.53202)
exec(src); own = {x: boards(x) for x in 'ac'}
exec(src.replace("/slips-*/", "/slipsfixed-*/")); own['f'] = boards('f')
exec(src.replace("/slips-*/", "/far-*/")); far = {x: boards(x) for x in 'acf'}
def shares(B, arm):
    """Loss in percent of the rate, and its mean over resampled seeds."""
    u, at = np.unique([k[0] for k in B], return_inverse=True)
    r = np.array([one(v, 1)[0] for v in B.values()]) / RATE[arm] * 100
    I = rng.integers(0, len(u), (8000, len(u)))
    return r.mean(), np.bincount(at, r, len(u))[I].sum(1) / np.bincount(at)[I].sum(1), len(r), len(u)
say = lambda m, b: f'{m:+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}]'
for arm in 'acf':
    if not far[arm]: continue
    (m, b, n, s), (m0, b0, n0, s0) = shares(far[arm], arm), shares(own[arm], arm)
    print(f'{ARMS[arm]:26} far {say(m, b)} on {n} boards of {s} seeds, own {say(m0, b0)} on {n0} of {s0}, difference {say(m - m0, b - b0)}')
    if arm == 'f': print(f'  100L average at least about {185.36 / (1 + m / 100):.1f} [{185.36 / (1 + np.percentile(b, 97.5) / 100):.1f}, {185.36 / (1 + np.percentile(b, 2.5) / 100):.1f}] by the far boards')

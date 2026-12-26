"""whose.py BATCH_RESULTS   The loss by one lock on boards that V2 Wide 48 Net walked to, against the player's own boards. Written before the data."""
import sys, os, glob
here = os.path.dirname(os.path.abspath(__file__)); src = open(here + '/../newton/slips.py').read().split('rates = {}')[0]
RATE = dict(a=100 / 197.19, c=100 / 192.70, f=.53202); WIDE = 185.22; FLOOR = {k: 100 * (100 / WIDE / v - 1) for k, v in RATE.items()}
exec(src); own = {x: boards(x) for x in 'ac'}
exec(src.replace("/slips-*/", "/slipsfixed-*/")); own['f'] = boards('f')
exec(src.replace("/slips-*/", "/whose-*/")); new = {x: boards(x) for x in 'cf'}
exec(src.replace("sys.argv[1] + f'/slips-*/{arm}.csv'", "here + '/data/a.csv'")); new['a'] = boards('a')
def shares(B, arm):
    """Loss in percent of the rate, and its mean over resampled seeds."""
    u, at = np.unique([k[0] for k in B], return_inverse=True)
    r = np.array([one(v, 1)[0] for v in B.values()]) / RATE[arm] * 100
    I = rng.integers(0, len(u), (8000, len(u)))
    return r.mean(), np.bincount(at, r, len(u))[I].sum(1) / np.bincount(at)[I].sum(1), len(r), len(u)
say = lambda m, b: f'{m:+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}]'
for arm in 'acf':
    if not new[arm]: continue
    (m, b, n, s), (m0, b0, n0, s0) = shares(new[arm], arm), shares(own[arm], arm)
    print(f'{ARMS[arm]:26} on V2 Wide\'s boards {say(m, b)} ({n} boards, {s} seeds), own {say(m0, b0)}, difference {say(m - m0, b - b0)}, ratio {say(m / m0, b / b0)}, must be at least {FLOOR[arm]:.2f}')
    if arm == 'f': print(f'  100L average at least about {185.36 / (1 + m / 100):.1f} [{185.36 / (1 + np.percentile(b, 97.5) / 100):.1f}, {185.36 / (1 + np.percentile(b, 2.5) / 100):.1f}] by these boards')
W = [l.split(',') for f in glob.glob(here + '/data/walk*.txt') + glob.glob(sys.argv[1] + '/whose-*/walk.txt') for l in open(f) if l.count(',') == 2]
if W: print(f'the walker: {len(W)} seeds, {sum(int(x[1]) for x in W)} locks, {100 * sum(int(x[1]) for x in W) / sum(int(x[2]) for x in W):.2f} pieces per 100 rows')

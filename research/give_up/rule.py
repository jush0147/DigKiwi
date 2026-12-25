"""Restart rules for an unlimited record hunt. Everything here is fixed before any split trail is read.
Fits the walk on the fit games and writes results/rules.json
"""
import glob, json, math, statistics as st
import numpy as np

STEP, LAST, SETUP = 7, 154, 3.0
TARGETS = (159, 161, 166)
CASES = {'main': (4.0, 10.0), 'cap12': (4.0, 5.0), 'slow': (3.5, 10.0)}  # locks per second, least seconds per entry
GRID, LOW = 0.1, -20.0
CELLS = 1500


def load(pattern):
    return [json.loads(x) for f in sorted(glob.glob(f'results/games/{pattern}-*.jsonl')) for x in open(f)]


def seconds(locks, case):
    pace, least = CASES[case]
    return max(least, SETUP + locks / pace)


def phi(z):
    return .5 * math.erfc(-z / math.sqrt(2))


def model(games, col):
    """Mean and spread of the statistic per seven locks, and of the locks still needed at lock 154."""
    games = [g for g in games if len(g['trail']) == LAST // STEP]
    at = lambda g, k: g['trail'][k - 1][col]
    n = LAST // STEP
    drift = st.mean(at(g, n) - at(g, 1) for g in games) / (n - 1)
    start = [st.mean(at(g, 1) for g in games), st.stdev(at(g, 1) for g in games)]
    # Spread of the whole path, so that noise which later cancels is not counted as progress.
    spread = math.sqrt((st.variance([at(g, n) for g in games]) - start[1] ** 2) / (n - 1))
    x = [at(g, n) for g in games]
    y = [g['locks'] - LAST for g in games]
    slope, base = st.linear_regression(x, y)
    err = math.sqrt(sum((b - base - slope * a) ** 2 for a, b in zip(x, y)) / (len(x) - 2))
    return dict(drift=drift, spread=spread, start=start, slope=slope, base=base, err=err, n=len(games))


def solve(m, target, case):
    """Least statistic worth continuing at each check, by dynamic programming on the hit rate."""
    n = LAST // STEP
    xs = LOW + GRID * np.arange(CELLS)
    reach, shift = int(4 * m['spread'] / GRID) + 1, m['drift'] / GRID
    ks = range(int(shift) - reach, int(shift) + reach + 2)
    edge = lambda k: phi((k - shift) * GRID / m['spread'])
    kernel = np.array([edge(k + .5) - edge(k - .5) for k in ks])
    need = m['base'] + m['slope'] * xs
    win = np.array([phi((target + .5 - LAST - a) / m['err']) for a in need])
    left = np.clip(need, 0, target - LAST)
    end = seconds(LAST, case)
    more = np.array([seconds(LAST + a, case) - end for a in left])
    a, b = m['start']
    first = np.exp(-((xs - a) / b) ** 2 / 2) * GRID / b / math.sqrt(2 * math.pi)

    def run(rate):
        v, cut = win - rate * more, {}
        for k in range(n, 0, -1):
            cut[k * STEP] = float(xs[np.argmax(v > 0)]) if (v > 0).any() else 1e9
            v = np.maximum(v, 0)
            if k > 1:
                pad = np.concatenate([np.full(-min(ks[0], 0), v[0]), v, np.full(ks[-1], v[-1])])
                price = rate * (seconds(k * STEP, case) - seconds((k - 1) * STEP, case))
                v = np.convolve(pad, kernel[::-1], 'valid')[max(ks[0], 0):][:CELLS] - price
        return first @ v - rate * seconds(STEP, case), cut

    lo, hi = 1e-14, .1
    while hi / lo > 1.001:
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if run(mid)[0] > 0 else (lo, mid)
    return lo, run(lo)[1]


if __name__ == '__main__':
    games = load('fit')
    out = {}
    for name, col in (('score', 1), ('rows', 0)):
        m = model(games, col)
        print(name, {k: v if isinstance(v, (int, list)) else round(v, 4) for k, v in m.items()})
        for target in TARGETS:
            for case in CASES:
                rate, cut = solve(m, target, case)
                out[f'{name}/{target}/{case}'] = cut
                print(f'  {target} {case:5s} model hits per 1000 h {rate * 3.6e6:.4f} | quit below', ' '.join(f'{k}:{v:.1f}' for k, v in cut.items() if k % 14 == 0))
    json.dump(out, open('results/rules.json', 'w'), indent=1)

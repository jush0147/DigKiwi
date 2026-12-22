"""Hits per hour of each frozen rule against the deployed proof. Usage: python3 evaluate.py
Time per game comes from ordinary test games, survival of record games from weighted split trails."""
import glob, json, statistics as st
import numpy as np
from rule import CASES, STEP, TARGETS, load, seconds

rules = json.load(open('results/rules.json'))
games = load('test')
runs = [[json.loads(x) for x in open(l)] if (l := f'results/systems/{x.split()[1]}.jsonl') in glob.glob('results/systems/*') else None
        for x in open('systems.txt')]
runs = [r for r in runs if r is not None]
rng = np.random.default_rng(0)


def quit_at(trail, cut, col):
    return next((k * STEP for k, x in enumerate(trail, 1) if x[col] < cut[str(k * STEP)] - 1e-9), 999)


def proof(g, target):
    if target <= 161:
        return g[f'proof{target}'] or 999
    # Not recorded for 166. Extended from the two recorded targets.
    a, b = (g[f'proof{t}'] or t for t in (159, 161))
    return b + (b - a) / 2 * (target - 161)


def interval(top, bottom, keep, mass):
    """Resample split systems and games together."""
    out = []
    for _ in range(4000):
        i, j = rng.integers(len(mass), size=len(mass)), rng.integers(len(top), size=len(top))
        if mass[i].sum():
            out.append(keep[i].sum() / mass[i].sum() * top[j].sum() / bottom[j].sum())
    return np.percentile(out, [2.5, 97.5])


print(f'{len(games)} test games, mean {st.mean(g["locks"] for g in games):.2f}, {len(runs)} split systems')
for target in TARGETS:
    wins = [[x for x in r if x['locks'] <= target] for r in runs]
    mass = np.array([sum(x['mass'] for x in r) for r in wins])
    p = mass.mean()
    roots = sum(len({x['root'] for x in r}) for r in wins)
    print(f'\n<={target}: probability {p:.2e} +- {mass.std(ddof=1) / len(mass) ** .5:.1e}, {roots} separate ancestors')
    for case in CASES:
        time = lambda stop: np.array([seconds(min(s, g['locks'], target), case) for s, g in zip(stop, games)])
        end = [proof(g, target) for g in games]
        bound = time(end)
        print(f'  {case:5s} full {time([999] * len(games)).mean():5.1f} s, proof {bound.mean():5.1f} s at lock {np.mean([min(a, g["locks"], target) for a, g in zip(end, games)]):5.1f}, {p / bound.mean() * 3.6e6:.2f} hits per 1000 h')
        for name, col in (('score', 1), ('rows', 0)):
            cut = rules[f'{name}/{target}/{case}']
            stop = [min(a, quit_at(g['trail'], cut, col)) for a, g in zip(end, games)]
            spent = time(stop)
            keep = np.array([sum(x['mass'] for x in r if quit_at(x['trail'], cut, col) == 999) for r in wins])
            lo, hi = interval(bound, spent, keep, mass)
            print(f'        {name}: {spent.mean():5.1f} s, median stop {np.median(stop):.0f}, keeps {keep.sum() / mass.sum():6.1%} of records, x{keep.sum() / mass.sum() * bound.mean() / spent.mean():.2f} [{lo:.2f}, {hi:.2f}]')

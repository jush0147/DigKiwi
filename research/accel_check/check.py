"""check.py BATCH_RESULTS DENSE_LEAF_RESULTS   Neon's faster player against the one on main, game by game."""
import csv, glob, re, sys
import numpy as np
rng = np.random.default_rng(3)
base = {l.split(',')[0]: int(l.split(',')[1]) for f in glob.glob(sys.argv[2] + '/dense-*.csv') for l in open(f)}
G = [l.strip().split(',') for f in glob.glob(sys.argv[1] + '/accel-*/games.csv') for l in open(f)]
bad = [g for g in G if g[1] != 'finish' or g[2] != '100']; print('games', len(G), 'not finished:', bad)
d = np.array([int(g[3]) - base[g[0]] for g in G if g not in bad]); m = d[rng.integers(0, len(d), (10000, len(d)))].mean(1)
print('mean pieces: main %.3f, faster %.3f, difference %+.3f [%+.3f, %+.3f]' % (np.mean([base[g[0]] for g in G if g not in bad]), np.mean([int(g[3]) for g in G if g not in bad]), d.mean(), *np.percentile(m, (2.5, 97.5))))
print('same number of pieces %.1f%%, sd of the difference %.2f, from %d to %d; at most 165 pieces: main %d, faster %d' % (100 * (d == 0).mean(), d.std(), d.min(), d.max(), sum(base[g[0]] <= 165 for g in G), sum(int(g[3]) <= 165 for g in G)))
R = []
for f in sorted(glob.glob(sys.argv[1] + '/accel-*/time.csv')):
    T = {'main': [], 'faster': []}
    for l in open(f): a, s, i, us = l.split(','); T[a].append(int(us) / 1000)
    cpu = re.search(r'Model name:\s*(.*)', open(f.replace('time.csv', 'about.txt')).read())[1]; q = {k: (np.mean(v), np.percentile(v, 95), np.percentile(v, 99), 100 * np.mean(np.array(v) > 250)) for k, v in T.items()}
    R.append((q['faster'][0] / q['main'][0], q, cpu)); print('%-45s mean %.1f -> %.1f ms (%.3f)  95%% %.0f -> %.0f  99%% %.0f -> %.0f  over 250 ms %.1f%% -> %.1f%%' % (cpu, q['main'][0], q['faster'][0], R[-1][0], q['main'][1], q['faster'][1], q['main'][2], q['faster'][2], q['main'][3], q['faster'][3]))
if R:
    r = np.log([x[0] for x in R]); b = np.exp(r[rng.integers(0, len(r), (10000, len(r)))].mean(1)); print('time per lock, faster / main: %.3f [%.3f, %.3f] over %d machines' % (np.exp(r.mean()), *np.percentile(b, (2.5, 97.5)), len(r)))

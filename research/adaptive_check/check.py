"""check.py BATCH_RESULTS   Neon's early stop (#145) against the one on main, game by game."""
import csv, glob, re, sys
import numpy as np
rng = np.random.default_rng(3)
base = {l.split(',')[0]: int(l.split(',')[3]) for f in glob.glob(sys.argv[1] + '/accel-*/games.csv') for l in open(f)}
G = [l.strip().split(',') for f in glob.glob(sys.argv[1] + '/adaptive-*/games.csv') for l in open(f)]
bad = [g for g in G if g[1] != 'finish' or g[2] != '100']; print('games', len(G), 'not finished:', bad)
d = np.array([int(g[3]) - base[g[0]] for g in G if g not in bad]); m = d[rng.integers(0, len(d), (10000, len(d)))].mean(1)
print('mean pieces: main %.3f, early stop %.3f, difference %+.3f [%+.3f, %+.3f]' % (np.mean([base[g[0]] for g in G if g not in bad]), np.mean([int(g[3]) for g in G if g not in bad]), d.mean(), *np.percentile(m, (2.5, 97.5))))
print('same number of pieces %.1f%%, sd of the difference %.2f, from %d to %d; at most 165 pieces: main %d, early stop %d' % (100 * (d == 0).mean(), d.std(), d.min(), d.max(), sum(base[g[0]] <= 165 for g in G), sum(int(g[3]) <= 165 for g in G)))
R = []
for f in sorted(glob.glob(sys.argv[1] + '/adaptive-*/time.csv')):
    T = {'main': [], 'adapt': []}
    for l in open(f): a, s, i, us, w = l.split(','); T[a].append(int(us) / 1000)
    cpu = re.search(r'Model name:\s*(.*)', open(f.replace('time.csv', 'about.txt')).read())[1]; q = {k: (np.mean(v), np.percentile(v, 95), np.percentile(v, 99), 100 * np.mean(np.array(v) > 250)) for k, v in T.items()}
    R.append((q['adapt'][0] / q['main'][0], q, cpu)); print('%-45s mean %.1f -> %.1f ms (%.3f)  95%% %.0f -> %.0f  99%% %.0f -> %.0f  over 250 ms %.1f%% -> %.1f%%' % (cpu, q['main'][0], q['adapt'][0], R[-1][0], q['main'][1], q['adapt'][1], q['main'][2], q['adapt'][2], q['main'][3], q['adapt'][3]))
if R:
    r = np.log([x[0] for x in R]); b = np.exp(r[rng.integers(0, len(r), (10000, len(r)))].mean(1)); print('time per lock, early stop / main: %.3f [%.3f, %.3f] over %d machines' % (np.exp(r.mean()), *np.percentile(b, (2.5, 97.5)), len(r)))
W = [int(l.split(',')[4]) for f in glob.glob(sys.argv[1] + '/adaptive-*/time.csv') for l in open(f) if l.startswith('adapt') and l.strip().split(',')[4]]
if W: print('futures per lock %.1f over %d locks' % (np.mean(W), len(W)))
F = [l.strip().split(',') for f in glob.glob(sys.argv[1] + '/adaptive-*/off.csv') for l in open(f)]; print('option off: %d games, %d differ from main' % (len(F), sum(int(p) != base[s] for s, p in F)))

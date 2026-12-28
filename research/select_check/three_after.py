"""three_after.py INSTALLED GAMES.csv DIR..     After the fact: both samples of `sel_v2` against the shipped player together, halves of the new one, and steeper weights for good games."""
import sys, json, csv, gzip, numpy as np
G = {k: {} for k in ('net', 'sel', 'wide')}
for d in sys.argv[3:]:
    for k in G: G[k].update((r['seed'], r['pieces']) for r in map(json.loads, open(f'{d}/{k}.jsonl')))
K = sorted(G['net']); P = {k: np.array([g[s] for s in K]) for k, g in G.items()}; r = np.random.default_rng(1)
old = {j['seed']: j['pieces'] for j in map(json.loads, gzip.open(sys.argv[1], 'rt'))}; sel = {q['seed']: int(q['sel_locks']) for q in csv.DictReader(gzip.open(sys.argv[2], 'rt'))}; O = sorted(set(map(str, old)) & set(sel)); old = {str(k): v for k, v in old.items()}
a, b = np.array([sel[s] for s in O]), np.array([old[s] for s in O])
def say(name, x, y):
    n = len(x); I = [r.integers(0, n, n) for _ in range(10000)]; ci = lambda f: '%+.3f [%+.3f, %+.3f]' % (f(np.arange(n)), *np.percentile([f(i) for i in I], [2.5, 97.5]))
    print(f'{name}, {n} openings: {ci(lambda i: (x[i] - y[i]).mean())} pieces; ' + ', '.join(f'good games ({t} a piece) {ci(lambda i: np.exp(-t * (x[i] - 183.)).mean() / np.exp(-t * (y[i] - 183.)).mean())[1:]}' for t in (.25, .5)))
print(len(O), 'old openings,', len(K), 'new')
say('sel_v2 minus net, both samples', np.r_[a, P['sel']], np.r_[b, P['net']])
say('sel_wide minus net', P['wide'], P['net']); say('sel_v2 against sel_wide', P['sel'], P['wide'])
at = np.random.default_rng(2).permutation(len(K)); h = len(K) // 2
for q, i in (('one half', at[:h]), ('other half', at[h:])): say(f'sel_wide minus net, {q}', P['wide'][i], P['net'][i])

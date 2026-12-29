"""grade.py RESULTS TRACES.. [split TAILS..] [check TAILS..]     The registered reading of README.md. TRACES: lines seed,pieces,lock,rows left,cost of `tail NET trace` for good.txt and some.txt. RESULTS: the folder with the
give-up study's games.csv (the lock at which the proof of Bound ends a game). TAILS: tail.csv of `tail` with LEAVE for 165 pieces, after `check` for 175."""
import csv, glob, json, os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[1:]; c = a.index('check') if 'check' in a else len(a); a, checks = a[:c], a[c + 1:]; k = a.index('split') if 'split' in a else len(a); traces, tails = a[1:k], a[k + 1:]
J = json.load(open(H + '/' + os.environ.get('RULE_FILE', 'rule.json'))); A, B, C = J['fit']; RULE = {int(t): np.array(v) for t, v in J['leave_above'].items()}; TARGET = int(os.environ.get('TARGET', 165))      # part C: RULE_FILE=console_rule.json TARGET=165 or 160
OLD = json.load(open(H + '/give-up.json')); START, PPS, FLOOR = 2., 4., 10.; TIMES = 10000
G = {}
for f in traces:
    for l in open(f): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(r), float(c)))
listed = {n: [l.strip().split(',') for l in open(f'{H}/{n}.txt')] for n in ('good', 'some')}; missing = [s for v in listed.values() for s, n in v if s not in G]; wrong = [s for v in listed.values() for s, n in v if s in G and (G[s][0] != int(n) or len(G[s][1]) != int(n))]
MODE = os.environ.get('HITS', 'same')      # same: games that came out as stored; new: only the two later sets; traced: the traced results alone. See the correction in README.md
print(f'{len(G)} traces; missing {len(missing)}, other result than stored {len(set(wrong))}; hits: {MODE}')
proof = {v[0]: [int(x) or 999 for x in v[3].split()] for f in glob.glob(a[0] + '/giveup-*/games.csv') for v in (l.split(',') for l in open(f))}; AT = [159, 161, 167, 170, 172, 175]
def leave(s, t):
    """The lock at which the rule gives the game up, 999 for never."""
    n, x = G[s]; g = np.array([i + A + B * r + C * c for i, (r, c) in enumerate(x)]); m = min(t, len(g)); out = np.flatnonzero(g[:m] > RULE[t][:m]); return int(out[0]) if len(out) else 999      # a cost the judge cannot read is not above
def rows(s, t):
    x = G[s][1]; return next((OLD['first'] + 7 * i for i, need in enumerate(OLD['rows'][str(t)]) if OLD['first'] + 7 * i < len(x) and 100 - x[OLD['first'] + 7 * i][0] < need), 999)
secs = lambda q: np.maximum(FLOOR, START + np.asarray(q) / PPS); r = np.random.default_rng(1)
good = [(s, G[s][0]) for s in G if G[s][0] <= 175] if MODE == 'traced' else [(s, int(n)) for s, n in listed['good'] if s in G and s not in wrong and (MODE == 'same' or s not in proof)]; some = [(s, int(n)) for s, n in listed['some'] if s in G]; I = r.integers(0, len(some), (TIMES, len(some)))
def time(t, how):
    p = np.array([np.interp(t, AT, proof[s]) for s, _ in some]); p = np.minimum(p, [min(n, t) for _, n in some]); return secs(p), secs(np.minimum(p, [how(s, t) for s, _ in some]))
ci = lambda v: '[%.2f, %.2f]' % tuple(np.percentile(v, [2.5, 97.5]))
for t in [t for t in (165, 167, 170, 172, 175) if t in RULE]:
    hit = [s for s, n in good if n <= t]; K = r.integers(0, len(hit), (TIMES, len(hit)))
    for name, how in (('expected count', leave),) + ((('rows only, #95 again', rows),) if str(t) in OLD['rows'] else ()):
        b, q = time(t, how); keep = np.array([how(s, t) >= dict(good)[s] for s in hit]); x = keep.mean() * b.mean() / q.mean(); X = keep[K].mean(1) * b[I].mean(1) / q[I].mean(1)
        print(f'target {t}, {name}: keeps {keep.sum()} of {len(hit)} ({keep.mean():.0%}), a try {b.mean():.1f} -> {q.mean():.1f} s; hits an hour x{x:.2f} {ci(X)}' + (f'   MAIN A: {"pass" if np.percentile(X, 2.5) > 1.3 else "no"}' if (t, name) == (172, 'expected count') else ''))
g = np.concatenate([[i + A + B * q + C * c - n for i, (q, c) in enumerate(x) if c == c and i % 10 == 0] for n, x in (G[s] for s, _ in some)]); print(f'expected count minus the real one in the ordinary games: {g.mean():+.2f} pieces')
def read(files):
    P = {}
    for f in files:
        for l in open(f):
            v = l.strip().split(',')
            if len(v) > 14: P.setdefault(v[1], {})[v[0]] = float(v[-1])
    return P
def kept(P, n): S = sorted(P[n]); x, y = np.array([P[n][s] for s in S]), np.array([P[n + '+leave'][s] for s in S]); W = r.integers(0, len(S), (TIMES, len(S))); return len(S), x.mean(), y.sum() / x.sum(), y[W].sum(1) / x[W].sum(1)
if checks:
    P = read(checks); m, x, f, F = kept(P, 'plain*3'); hit = np.array([leave(s, 175) >= n for s, n in good]); X = hit[r.integers(0, len(hit), (TIMES, len(hit)))].mean(1)
    print(f'CHECK at 175: splitting, {m} groups, chance {x:.4f} against {len(good) / 12072:.4f} counted, the rule keeps {f:.0%} {ci(F)}; counted games {hit.mean():.0%} {ci(X)}')
if tails:
    P = read(tails); b, q = time(TARGET, leave)
    for n in [n for n in P if n + '+leave' in P]:
        m, x, f, F = kept(P, n); X = F * b[I].mean(1) / q[I].mean(1)
        print(f'splitting, {TARGET}, {n.split(":")[0]}: {m} groups, chance {x:.2e}, the rule keeps {f:.0%} {ci(F)}; a try {b.mean():.1f} -> {q.mean():.1f} s; hits an hour x{f * b.mean() / q.mean():.2f} {ci(X)}' + (f'   MAIN B: {"pass" if np.percentile(X, 2.5) > 1.3 else "no"}' if n.startswith('price') else ''))

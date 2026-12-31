"""room.py FILES..     Output of `second_level` with ALL=1. The room in the next lock as in #212 (`halves.py`, corrected twice), once with the quick follower and once with the player of #411
playing on, over V2 Wide 48 Net's own lock and over the lock of #411's player. Boards without a choice count as nothing. 95% by whole walks, the same draws for all lines."""
import sys, os, gzip, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.argv, files = [os.path.join(here, '../headroom/halves.py'), 'none'], sys.argv[1:]
src = open(sys.argv[0]).read().replace('__file__', 'sys.argv[0]'); exec(src[:src.index("if __name__ == '__main__'")])
BOARDS = 3206; A = {}
for l in gzip.open(os.path.join(here, 'boards-all.tsv.gz'), 'rt'):
    p = l.rstrip('\n').split('\t'); A[p[0], p[1]] = set(map(int, p[5].split(',')))
D = {}
for f in files:
    for l in open(f):
        s, t, c, *x = l.rstrip('\n').split('\t'); r = {}
        for y in x: k, v = y.split('='); w, j = k.split(':'); r[w, int(j)] = np.array(v.split(','), float)
        assert (s, t) not in D and (not r or {j for _, j in r} == A[s, t] | {int(c)}), (s, t); D[s, t] = int(c), r
print(len(D), 'of', len(A), 'boards with a choice;', sum(1 for c, r in D.values() if r), 'played,', sum(len(r) // 2 for c, r in D.values()), 'locks, futures', {len(v) for c, r in D.values() for v in r.values()}, '; #411 plays another lock on', sum(c > 0 for c, r in D.values()))
K = sorted({s for s, _ in A}); at = np.array([K.index(s) for s, _ in D]); W = np.random.default_rng(1).multinomial(len(K), np.ones(len(K)) / len(K), 10000); share = len(D) / len(A) * BOARDS / len(K); X = {}
def ci(x): g = np.bincount(at, x, len(K)); v = W @ g / len(K) / share; return f'{g.sum() / len(K) / share:+.2f}% [{np.percentile(v, 2.5):+.2f}, {np.percentile(v, 97.5):+.2f}]'
for w in 'quick', 'trials':
    for ref in 'V2 Wide 48 Net', '#411':
        B = []
        for c, r in D.values():
            i = c if ref == '#411' else 0; j = sorted((j for v, j in r if v == w), key=lambda j: j != i); B.append((0, 0, 0, [r[w, k] for k in j] or [np.zeros(48)]))
        X[w, ref] = x = four(np.array([parts(b, 48) for b in B]) * 100 / PACE)
        print(f'{w} plays on, room over {ref}:', ', '.join(f'{n} {ci(x[:, i])}' for i, n in enumerate(NAMES)))
    X[w] = np.array([(r[w, 0] - r[w, c]).mean() if r else 0. for c, r in D.values()]) * 100 / PACE; print(f'{w} plays on: the lock of #411 saves', ci(X[w]))
for ref in 'V2 Wide 48 Net', '#411': print(f'room over {ref}, trials less quick', ci(X['trials', ref][:, 2] - X['quick', ref][:, 2]))
print('MAIN: room over #411 with itself playing on, corrected twice', ci(X['trials', '#411'][:, 2]))

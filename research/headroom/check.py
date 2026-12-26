"""check.py FILE..   Does the ruler of headroom.py find room that is known to be there? Input: the output of `headroom_check`, a weaker player's walk.
Known room: what the lock of V2 Wide 48 Net saves over the walker's own, paired in all futures and without any choice made on them, so without bias.
The ruler (headroom.py as frozen, never told which lock that is) must find at least that much. `test SEED` runs it on made-up boards."""
import sys, os, tempfile, numpy as np
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'headroom.py')).read(); exec(src[:src.index("if sys.argv[1] == 'test'")])
def load(lines):
    A = []; K = []
    for l in lines:
        if l.count('|') != 1 or not l.endswith('\n'): continue
        a, b = l.strip().split('|'); b = b.split(','); at = int(b[0]); c = np.array(b[1:], float) / 1000; own = np.array(a.split(';')[1].split(',')[1:], float) / 1000
        if at and len(c) != len(own): continue
        A.append(a + '\n'); K.append((at, (own - c).mean() if at else 0., at >= int(a.split(';')[0].split(',')[3])))
    f = tempfile.NamedTemporaryFile('w', delete=False); f.writelines(A); f.close(); B = read([f.name]); os.unlink(f.name); assert len(B) == len(A), 'a line was not read'
    return B, K
def check(B, K, boot=200):
    rng = np.random.default_rng(1); _, at = np.unique([b[0] for b in B], return_inverse=True); k = at.max() + 1; s = 100 / PACE; g = np.array([x[1] for x in K])
    report(B, max(len(b[3][0]) for b in B), boot); by = [np.flatnonzero(at == j) for j in range(k)]; M = []
    for _ in range(boot):
        i = np.concatenate([by[j] for j in rng.integers(0, k, k)]); S = [B[j] for j in i]; M.append((g[i].mean() * s, model(S, fit(S), rng) * s))
    M = np.array(M); m = (g.mean() * s, model(B, fit(B), rng) * s); say = lambda n, x, v: print(f'{n}: {x:+.2f}% [{np.percentile(v, 2.5):+.2f}, {np.percentile(v, 97.5):+.2f}]')
    print(f'V2 Wide 48 Net takes another lock on {np.mean([x[0] > 0 for x in K]):.1%}, one missing from the list on {np.mean([x[2] for x in K]):.1%} (worth {np.mean([x[1] * x[2] for x in K]) * s:+.2f}%)')
    say('known room', m[0], M[:, 0]); say('found by the ruler', m[1], M[:, 1]); say('found less known', m[1] - m[0], M[:, 1] - M[:, 0])
if sys.argv[1] == 'test':
    rng = np.random.default_rng(int(sys.argv[2]))
    for spread, weak, strong in ((.12, .0, .0), (.12, .10, .05), (.12, .2, .1)):         # spread of the true costs, and errors of the two players' words
        L = []; T = []; Z = []
        for i in range(3000):
            k = rng.integers(1, 6); true = np.r_[0, rng.exponential(.25, k - 1)] + rng.normal(0, .02, k); w = true + weak * rng.normal(size=k); o = np.argsort(w); true, w = true[o], w[o] - w.min(); st = int(np.argmin(true + strong * rng.normal(size=k)))
            c = true[:, None] + rng.normal(5, .6, 48) + rng.normal(0, .25, (k, 48)); d = c[:, :12] - c[0, :12]; e = d.std(1, ddof=1) / 12 ** .5; bad = (d.mean(1) > .35) & (d.mean(1) > 3 * e); T.append(true[0] - true.min()); Z.append(true[0] - true[st]); mil = lambda x: ''.join(f',{1000 * v:.0f}' for v in x)
            L.append(f'{i // 60},{i},1,{k};' + (';'.join(f'{a:.3f}{mil(x[:12] if y else x)}' for a, x, y in zip(w, c, bad)) if k > 1 else '0.000') + f'|{st}' + (mil(c[st]) if st else '') + '\n')
        print(f'\ntruth: known room {np.mean(Z) * 100 / PACE:.2f}%, all room {np.mean(T) * 100 / PACE:.2f}%'); check(*load(L), 40)
else: check(*load([l for f in sys.argv[1:] for l in open(f)]))

"""play.py OUT NET [NAME=VALUE ..] turns=N     Plays with a finished network and learns nothing: pieces per 100 rows, with error, for the settings given (beam, depth, games, steps). The first tenth, and at least 48 locks, are left out: a game begins with an empty stack, which is cheap.
OUT.boards.txt: the stacks (seven rows) the first 256 games passed through, one game a line, for research/fresh/boards.py.
With race=100: the locks of the first whole race of every game instead. Give enough turns for the slowest."""
import sys, time; L = [a for a in sys.argv[3:] if not a.startswith('turns=')]; T = int([a for a in sys.argv[3:] if a.startswith('turns=')][0][6:]); net = sys.argv[2]; sys.argv = ['x', sys.argv[1], *L]
import numpy as np, jax, jax.numpy as jnp, learn as M, cheese as C
w, r = M.net(net); g, c = r['g'], 0.0 if M.P.pure else float(M.P.far); key = jax.random.key(int(M.P.seed) + 99); s = C.fresh(key, M.P.games, M.P.race or C.ENDLESS)
v0 = M.begin(w, key, g) if M.P.pure else 0.0
@jax.jit
def go(s, k):
    def f(s, k): s, o = M.step(w, s, k, g, c, v0); return s, (o['dig'], o['dead'], s['board'][:256, 1:8], o['done'])
    s, (d, x, b, f) = jax.lax.scan(f, s, jax.random.split(k, M.P.steps)); return s, d.sum(0), x.sum(0), b, f
t = time.time(); D, X, B, F = [], [], [], []
for i in range(T):
    s, d, x, b, f = go(s, jax.random.fold_in(key, i)); D.append(np.asarray(d)); X.append(np.asarray(x)); B.append(np.asarray(b)); F.append(np.asarray(f))
    if i == 0: t1 = time.time()
b = max(T // 10, -(-48 // M.P.steps)); D, X = np.array(D)[b:].sum(0), np.array(X)[b:].sum(0); n = (T - b) * M.P.steps; m = D.mean() / n; e = D.std() / n / len(D) ** .5
line = f"{net.split('/')[-1]} beam {M.P.beam} depth {M.P.depth} deal {M.P.deal}: per 100 rows {100 / m:.2f} +- {100 / m * e / m:.2f}, lost per 1000 locks {1000 * X.mean() / n:.3f}, {M.P.games * M.P.steps * (T - 1) / max(time.time() - t1, 1e-9):.0f} locks a second"
F = np.concatenate(F)
if M.P.race:
    won = F.any(0); L = F.argmax(0)[won] + 1; line = f"{net.split('/')[-1]} beam {M.P.beam} depth {M.P.depth} deal {M.P.deal}: {won.sum()} of {len(won)} races of {M.P.race} rows, lost locks {int(X.sum())}, pieces {L.mean():.2f} +- {L.std() / len(L) ** .5:.2f}, sd {L.std():.2f}, best {L.min()}, slowest {L.max()}, {M.P.games * M.P.steps * (T - 1) / max(time.time() - t1, 1e-9):.0f} locks a second"
print(line); open(sys.argv[1] + '.log', 'a').write(line + '\n')
B = np.concatenate(B)[:140].astype(object); B = sum(B[:, :, y] << 10 * y for y in range(7)); open(sys.argv[1] + '.boards.txt', 'w').writelines(' '.join(map(str, x)) + '\n' for x in B.T)

"""test_see.py   checks see.py: the rules of what comes are the old ones, the marker is shown what really comes, and the luck it takes off is nothing on average, whatever the marker thinks."""
import sys; sys.argv = [sys.argv[0], 'x', 'race=40', 'tall=17', 'places=112', 'rounds=3', 'games=1024', 'mirror=0', 'wide=32', 'mid=16', 'pack=64', 'soon=101', 'see=8', 'draws=8']
import numpy as np, jax, jax.numpy as jnp, see as E, learn as M, cheese as C
bad = 0
def say(what, ok, more=''): global bad; bad += not ok; print('ok ' if ok else 'BAD', what, more, flush=True)
key = jax.random.key(5); w = E.start_(key); w = dict(w, s_w3=jax.random.normal(key, w['s_w3'].shape)); s = E.fresh_(key, 1024, 40); f = jax.jit(lambda s, k: M.step(w, s, k, 0.4, 0.02, 0.0)); g = 1024; T = 40; K, S, D = [], [], []
for t in range(T):
    s, o = f(s, jax.random.fold_in(key, t)); K.append(jax.device_get(o['k'])); S.append(jax.device_get(s)); D.append(np.asarray(o['dead'] | o['done']))
# what comes is what the marker was shown
def line(k, i, hid=True): q = [int(x) for x in k['queue'][i] if x < 7]; return q + ([int(x) for x in k['later'][i]] if hid else [])
wrong = shown = 0; holes = []; firsts = []; packs = []
for i in range(g):
    for t in range(T - 1):
        if D[t][i]: continue
        a, b = line(K[t], i), line(S[t], i); n = min(len(a), len(b)); wrong += a[:n] != b[:n]; ha = [int(x) for x in K[t]['holes'][i] if x < 10] + [int(x) for x in K[t]['below'][i]]; hb = [int(x) for x in S[t]['holes'][i] if x < 10] + [int(x) for x in S[t]['below'][i]]; n = min(len(ha), len(hb)); wrong += ha[:n] != hb[:n]; shown += 2
        known = [int(x) for x in S[t]['queue'][i] if x < 7]; bag = int(S[t]['bag'][i]); k = bin(bag).count('1') % 7; rest = [int(x) for x in S[t]['later'][i]][:k]; wrong += sorted(rest) != [p for p in range(7) if bag % 127 >> p & 1]; packs.append(sorted(int(x) for x in S[t]['later'][i][k:k + 7])[:7] if k < 2 else None)
say('pieces and holes that came are the ones shown before, and the bag is what is left of it', wrong == 0, f'{shown} moments')
say('a whole bag holds every piece once', all(p == list(range(7)) for p in packs if p and len(p) == 7))
# one moment only: two moments of a game can show the same holes
b = S[T - 1]['below']; b = np.concatenate([b] + [np.asarray(E.more(jax.random.fold_in(key, 500 + j), {x: jnp.asarray(S[T - 1][x]) for x in S[0]})['below']) for j in range(5)]); N = np.zeros((10, 10)); np.add.at(N, (b[:, :-1].ravel(), b[:, 1:].ravel()), 1); W = C.WEIGHT; P = np.tile(W, (10, 1)) * (1 - np.eye(10)); P /= P.sum(1, keepdims=True); E_ = N.sum(1, keepdims=True) * P; chi = ((N - E_)[E_ > 0] ** 2 / E_[E_ > 0]).sum()
say('holes follow the rule of Jstris', N.diagonal().sum() == 0 and chi < 80 + 4 * 160 ** .5, f'chi square {chi:.0f} for 80')
p = np.concatenate([x['later'][:, 0][(x['bag'] == 0) | (x['bag'] == 127)] for x in S]); c = np.bincount(p, minlength=7); say('first piece of a new bag: all alike', ((c - c.mean()) ** 2 / c.mean()).sum() < 6 + 4 * 12 ** .5, str(c))
# the luck is nothing on average, over new futures of the same moment, with a marker that knows nothing (random numbers; a new network says 0 to everything)
k = {x: jnp.asarray(K[20][x]) for x in K[20] if x != 'luck'}; L = jax.jit(lambda z: E.luck(w, dict(k, **E.more(jax.random.fold_in(z, 1), k)), jax.random.fold_in(z, 2))); L = np.stack([np.asarray(L(jax.random.fold_in(key, 900 + j))) for j in range(400)]); z = L.mean(0) / (L.std(0) / 20)
say('luck is nothing on average at every moment', abs(z.std() - 1) < 0.1 and abs(z.mean()) < 0.13, f'mean of z {z.mean():.3f}, spread of z {z.std():.3f}, luck itself {L.std():.3f}')
print('all good' if not bad else f'{bad} BAD')

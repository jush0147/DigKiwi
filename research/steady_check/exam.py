"""exam.py EVEN PRICES PICKS_NET PICKS_LUCK CHOICES..     The exam of the games that go well for the cheap slow player of #411. EVEN: folder research/even of `research/opus/even-futures`, whose lucky_exam.py prices
the locks and whose picks (r48 V2 Wide 48 Net, lr Luck) are read as they are. CHOICES: lines of `cheap_choice` on the same boards, seed + draw * 10^18, lock, place in the list, plays, seconds. `first` always plays the
lock with the best word, which the cheap player starts from here. In a game it starts from the word of one draw of 48 futures, so its fair rival here is `first`."""
import sys, numpy as np
even, prices, net, luck, *files = sys.argv[1:]; sys.argv = [even + '/lucky_exam.py', prices, net]; src = open(even + '/lucky_exam.py').read().replace('os.path.dirname(os.path.abspath(__file__))', 'EVEN'); EVEN = even
head, tail = src.split("for a, b in [(a, b) for a, b in (('e48'"); exec(head)
R0, S0 = R, S
r48 = {h: dict(G['r48', h]) for h in GOALS}; keys0 = list(keys); seen0 = set(seen)
sys.argv = [even + '/lucky_exam.py', prices, luck]; exec(src.split("for a, b in [(a, b) for a, b in (('e48'")[0]); lr = {h: dict(G['lr', h]) for h in GOALS}; assert keys == keys0
gain = {(k, h): np.array([price(c[0][1][:len(x)], h) - price(x, h) for _, x in c]) * 100 / .535 for k, c in C.items() if c for h in GOALS}
pick, n, plays, secs = {}, {}, 0, 0.
for f in files:
    for l in open(f):
        s, t, i, p, q = l.split('\t'); k = str(int(s) % 10 ** 18), int(t); assert k in seen0; pick.setdefault(k, []).append(int(i)); plays += int(p); secs += float(q)
draws = {len(v) for v in pick.values()}; assert set(pick) == seen0, (len(pick), len(seen0)); total = sum(map(len, pick.values()))
print(f'cheap: draws a board {draws}, {plays / total:.1f} plays and {secs / total:.3f} s a board with a choice (one thread), another lock than the first on {100 * np.mean([np.mean(np.array(v) > 0) for v in pick.values()]):.1f}% of them')
arm = {'cheap': {h: {k: np.mean([gain[k, h][i] for i in v]) for k, v in pick.items()} for h in GOALS}, 'first': {h: {k: 0. for k in pick} for h in GOALS}, 'net': r48, 'luck': lr}
val = lambda n, h: np.array([arm[n][h].get(k, 0.) for k in keys])
for a, b in (('cheap', 'first'), ('cheap', 'net'), ('first', 'net'), ('luck', 'net'), ('cheap', 'luck')):
    for h in GOALS: d = ci(val(a, h) - val(b, h)); print(f'{a} minus {b}, T {h}: ' + '%+.3f%% [%+.3f, %+.3f]' % d + (' = %.2f [%.2f, %.2f] times' % tuple(np.exp(h * 140 * x * .00535) for x in d) if h else ''))
d = val('cheap', 1.35) - val('net', 1.35); print('cheap minus net, T 1.35, two halves of the seeds: %+.3f%% %+.3f%%' % tuple(d[S % 2 == i].mean() for i in (0, 1)))

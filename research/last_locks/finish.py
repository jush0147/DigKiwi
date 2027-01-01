"""finish.py DECIDE BOARDS -- FLAGS.. > FILE   The player goes on from every board of `make.py`, through every order of the unseen pieces that it may still need.
One line a board: id, orders done in time, all orders, the ones done (= stands for the only one where nothing is unseen), - if none. What shows up too late to be used is drawn with a fixed seed."""
import random, sys
from sim import *
a = sys.argv.index('--'); P = Player(sys.argv[1], *sys.argv[a + 1:])
def words(bag, n): return [''] if n <= 0 else [p + w for p in bag for w in words([q for q in bag if q != p] or list(BAG), n - 1)]
for l in open(sys.argv[2]):
    i, left, rows, hold, pieces, bag, *b = l.split(); left, rows, locked, seen, done = int(left), int(rows), int(b[16]), {}, []; goal = locked + left; W = words(sorted(bag, key=BAG.index), left - 6)
    for w in W:
        rng = random.Random(w); o = dict(current=pieces[0], next=list(pieces[1:]), hold=hold, garbage_rows=rows, remaining=rows, locked=locked, rows=[int(x) for x in b[:16]] + [0] * 4)
        for t in range(left):
            d = seen[t, w[:t]] if (t, w[:t]) in seen and t <= len(w) else P.ask(o, goal)
            if t <= len(w): seen[t, w[:t]] = d
            if d['action'] != 'play': break
            piece = w[t] if t < len(w) else rng.choice(bag_left(o)); assert piece in bag_left(o); o = lock(o, d, piece, None)
            if not o['remaining']: done.append(w or '='); break
    print(i, len(done), len(W), ','.join(done) or '-', flush=True)

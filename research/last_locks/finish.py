"""finish.py DECIDE SOLVED BOARDS -- FLAGS.. > FILE   The player goes on from every board that solve.cpp found worth something, through every order of the unseen pieces that can be done at all.
One line a board: id, orders done in time. What shows up too late to be used is drawn with a fixed seed."""
import random, sys
from sim import *
a = sys.argv.index('--'); D, solved, boards = sys.argv[1:4]; P = Player(D, *sys.argv[a + 1:]); B = {l.split()[0]: l.split() for l in open(boards)}
for l in open(solved):
    i, left, rows, n, some, best, _, _, words = l.split()
    if words == 'none': continue
    b = B[i]; left, rows, done, seen = int(left), int(rows), 0, {}
    for w in words.split(','):
        w = '' if w == '-' else w; rng = random.Random(w); locked = int(b[-1]); goal = locked + left
        o = dict(current=b[4][0], next=list(b[4][1:]), hold=b[3], garbage_rows=rows, remaining=rows, locked=locked, rows=[int(x) for x in b[6:22]] + [0] * 4)
        for t in range(left):
            k = (t, w[:t])
            d = seen[k] if t <= len(w) and k in seen else P.ask(o, goal)
            if t <= len(w): seen[k] = d
            if d['action'] != 'play': break
            piece = w[t] if t < len(w) else rng.choice(bag_left(o)); assert piece in bag_left(o); o = lock(o, d, piece, None)
            if not o['remaining']: done += 1; break
    print(i, done, flush=True)

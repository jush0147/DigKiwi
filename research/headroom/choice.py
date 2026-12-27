"""choice.py DIR FILE..   What the locks chosen on the benchmark's boards by `slow_race .. boards` save (seed, lock, place in the list, plays, seconds), priced on the 48 measured futures, which the player never saw."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
B = w.measured(sys.argv[1].rstrip('/') + '/main.csv'); C = {(v[0], int(v[1])): (int(v[2]), int(v[3])) for f in sys.argv[2:] for v in (l.split('\t') for l in open(f))}; keys = [b for b in B if len(B[b][0]) < 2 or b in C]; at, k, R = w.weigh([b[0] for b in keys])
g = np.array([(lambda x, y: (x[:len(y)] - y).mean())(B[b][1][0], B[b][1][C[b][0]]) if b in C and C[b][0] else 0. for b in keys]); v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; n = [C[b] for b in keys if b in C]
print(f'{len(n)} boards with a choice: saves {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}] of the pace over all boards, another lock on {100 * sum(x[0] > 0 for x in n) / len(keys):.1f}%, {sum(x[1] for x in n) / len(keys):.1f} plays a board')

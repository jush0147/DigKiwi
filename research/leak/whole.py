"""whole.py FILE..     Whole games of end.py: locks of each other player minus the shipped one, bootstrap over games. ALPHA (default 0.05) sets the interval."""
import sys, os, random, statistics as s
R = [list(map(int, l.split())) for f in sys.argv[1:] for l in open(f)]; r = random.Random(1); a = float(os.environ.get('ALPHA', .05))
print(len(R), 'games, shipped mean', round(s.mean(x[2] for x in R), 3))
for i in range(3, len(R[0])):
    d = [x[i] - x[2] for x in R]; b = sorted(s.mean(r.choices(d, k=len(d))) for _ in range(20000))
    print(['x4', 'x16'][i - 3], f"{s.mean(d):+.4f} [{b[int(a / 2 * 20000)]:+.4f}, {b[int((1 - a / 2) * 20000)]:+.4f}]  better {sum(x < 0 for x in d)} worse {sum(x > 0 for x in d)} same {sum(x == 0 for x in d)}  sd {s.pstdev(d):.2f}")

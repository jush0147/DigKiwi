"""again.py FILE TIMES SEED     Every game of FILE again TIMES times: the same holes and the same six pieces seen at the start, the later pieces drawn anew by the 7-bag rule. The id gets the number of the draw. 25 stands for "no play known": use the mode rise of long/front.cpp."""
import sys, random
r = random.Random(int(sys.argv[3]))
for l in open(sys.argv[1]):
    i, q, h, f = l.split()
    for k in range(int(sys.argv[2])):
        s = q[:6]
        while len(s) < len(q): a = [x for x in 'IOTSZJL' if x not in s[len(s) // 7 * 7:]]; s += r.choice(a)
        print(i + '.%02d' % k, s, h, 25)

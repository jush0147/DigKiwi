"""rush.py FILES     Six holes in all, true pieces and holes known (not a live result): the fewest locks; the fewest when the first D holes must come as fast as they can; the fewest after the player's own first D holes; what the player used."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, a = sys.argv[:1], sys.argv[1:]
from parts import ci
for f in a:
    D = int(f[-1]); L = [list(map(int, l.split())) for l in open(f)]; ok = [x for x in L if min(x[1:]) >= 0]
    print(f'first {D} holes: {len(ok)} of {len(L)} boards solved; unsolved by column', [sum(x[i] < 0 for x in L) for i in (1, 2, 3, 5)])
    for t, g in [('locks for the first %d, shortest' % D, lambda x: x[1]), ('locks for the first %d, player' % D, lambda x: x[4]), ('six holes, fewest', lambda x: x[2]), ('six holes, first %d in a hurry' % D, lambda x: x[3]), ('six holes, first %d by the player' % D, lambda x: x[5]), ('six holes, all by the player', lambda x: x[6]),
                 ('cost of the hurry', lambda x: x[3] - x[2]), ('cost of the player\'s first %d' % D, lambda x: x[5] - x[2]), ('hurry minus player', lambda x: x[3] - x[5])]: print('   %-36s %.2f [%.2f, %.2f]' % ((t,) + ci(ok, g)))
    slow = [x for x in ok if x[4] > x[1]]; print('   the player was slower than the shortest on %.1f%%; there the hurry costs %.2f and the player %.2f' % (100 * len(slow) / len(ok), sum(x[3] - x[2] for x in slow) / len(slow), sum(x[5] - x[2] for x in slow) / len(slow)), '| hurry free of charge on %.1f%%, player on %.1f%%' % (100 * sum(x[3] == x[2] for x in ok) / len(ok), 100 * sum(x[5] == x[2] for x in ok) / len(ok)))

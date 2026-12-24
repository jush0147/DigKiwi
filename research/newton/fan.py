"""fan.py BATCH_RESULTS   How much of the slip is found with the k best-looking first locks. Written after the results were seen."""
import sys, os
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); src = open(here + '/slips.py').read()
exec(src.split('for arm in ARMS:')[0].replace('print(', '(lambda *a: None)('))
for arm in ARMS:
    B = boards(arm); full = None; out = []
    for k in range(2, 8):
        # Row 0 is the player's own lock, the others stand in order of the player's own score.
        s = np.mean([one(v[:k], 1)[0] for v in B.values()]) / rates[arm] * 100; out.append(s)
    n = [len(v) for v in B.values()]; w = [v[:, 2::2].mean(1).argmax() for v in B.values() if len(v) > 1]
    print(arm, 'slip with 1..6 other locks:', ' '.join(f'{x:.2f}' for x in out), '| boards with the most candidates %.0f%%' % (100 * np.mean(np.array(n) == max(n))), 'max', max(n), '| best lock is own %.0f%%' % (100 * np.mean(np.array(w) == 0)))

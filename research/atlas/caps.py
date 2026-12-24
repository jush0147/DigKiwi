"""The boards that strong play visits most, a board and its mirror image as one.
Usage: caps.py OUT N LOG..   OUT gets N boards (u64, the smaller of the two), most visited first, then their counts (u32)."""
import sys, numpy as np
from grow import R, flip
out, n = sys.argv[1], int(sys.argv[2])
seen, cnt, total = np.empty(0, 'u8'), np.empty(0, 'i8'), 0
for f in sys.argv[3:]:
    c = np.fromfile(f, R)['cap']
    u, k = np.unique(np.minimum(c, flip(c)), return_counts=True)
    total += len(c)
    seen, at = np.unique(np.concatenate([seen, u]), return_inverse=True)
    cnt = np.bincount(at, np.concatenate([cnt, k])).astype('i8')
o = np.lexsort((seen, -cnt))
q = np.cumsum(cnt[o]) / total
for k in (1000, 10000, 50000, 100000, 200000, 300000, 400000, 600000, 800000, 1000000, 1500000):
    if k <= len(q):
        print(f'the {k} most visited of {len(q)} boards hold {q[k - 1]:.4f} of play, the last {cnt[o][k - 1]} visits')
o = o[:n]
open(out, 'wb').write(seen[o].astype('<u8').tobytes() + cnt[o].astype('<u4').tobytes())

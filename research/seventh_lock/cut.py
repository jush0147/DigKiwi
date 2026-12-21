"""A second calculation for the two 010 IJSOZTL prefixes in cuts.txt.

Forget all untracked rows, movement, support and collision outside the
retained rows. NO in this relaxation rules out an eight-lock finish.
"""
from functools import lru_cache
import json
from pathlib import Path

R = 1023
rules = json.loads(Path('../../support/guideline.json').read_text())['minos']


def shapes(piece):
    cells = set(map(tuple, rules[piece]['coords']))
    out = set()
    for _ in range(4):
        x0 = min(x for y,x in cells)
        y0 = min(y for y,x in cells)
        for left in range(10 - max(x for y,x in cells) + x0):
            out.add(sum(1 << (10*(y-y0) + x-x0+left) for y,x in cells))
        cells = {(x,-y) for y,x in cells}
    return sorted(out)


pieces = {p: shapes(p) for p in 'JLOSTZ'}


@lru_cache(None)
def possible(board, digs, height, tail):
    """Return whether an abstract third dig can occur exactly at the end."""
    if not tail:
        return digs == 3
    need = 3-digs
    if need <= 0 or len(tail) < need or sum(p!='O' for p in tail) < need:
        return False
    if tail[-1] in 'OS':
        return False
    # Before the first dig or with column zero already occupied,
    # a bottom erasure must precede the last dig. No more I pieces.
    if height and (not digs or board&1):
        cap = sum(2 if p in 'OSZ' else 3 for p in tail[:-1])
        if (board & R).bit_count() + cap < 10:
            return False

    def place(mask, after):
        mask &= (1 << (10*height))-1
        if board & mask:
            return False
        z = board | mask
        h = height
        for r in reversed(range(height)):
            u = 10*r
            if (z >> u) & R == R:
                z = (z & ((1 << u)-1)) | ((z >> (u+10)) << u)
                h -= 1
        return possible(z, after, h, tail[1:])

    for m in pieces[tail[0]]:
        if m & R == (1,2,1)[digs] and place(m >> 10, digs+1):
            return True
    if len(tail) > need:
        for m in pieces[tail[0]]:
            for y in range(height+1):  # includes a completely invisible setup
                if place(m << (10*y), digs):
                    return True
    return False


def orders(q):
    if len(q)==1:
        yield q
    else:
        for i in (0,1):
            for rest in orders(q[1-i]+q[2:]):
                yield q[i]+rest


if __name__=='__main__':
    # I on cols 4..7, then J above it or S on the floor. In the
    # second case, J was deferred by using Hold on the second spawn.
    for label,board,q in [('IJ',240 | (32992 << 10),'SOZTLO'),
                          ('IS',240 | 24588,'JOZTLO')]:
        seq = sorted(set(orders(q)))
        for h in (1,2,3):
            possible.cache_clear()
            ok = [w for w in seq if possible(board & ((1<<(10*h))-1),0,h,w)]
            print(label, 'rows',h,'orders',len(seq),'possible',len(ok),
                  'example',ok[0] if ok else '-', 'states',possible.cache_info().misses)
            assert bool(ok)==(h<3)

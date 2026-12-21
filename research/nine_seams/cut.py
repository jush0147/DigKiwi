"""Small independent set calculation for the 02479372489 example.
Only the sole bottom square is allowed inside garbage. All other cells
must avoid the cap. Moving to any matching dig is free in this relaxation.
"""
from collections import Counter
import json
from pathlib import Path
rules = json.loads(Path('../../support/guideline.json').read_text())['minos']


def footprints(p,x):
    shape = set(map(tuple,rules[p]['coords']))
    out=set()
    for _ in range(4):
        y0=min(y for y,j in shape)
        bottom=[j for y,j in shape if y==y0]
        if len(bottom)==1:
            cells={(y-y0-1,j-bottom[0]+x) for y,j in shape if y!=y0}
            if all(0<=j<10 for y,j in cells):
                out.add(frozenset(cells))
        shape={(j,-y) for y,j in shape}
    return out


def clear(board):
    full={y for y,n in Counter(y for y,j in board).items() if n==10}
    return frozenset((y-sum(r<y for r in full),j) for y,j in board if y not in full)


def describe(board):
    return '/'.join(''.join('#' if (y,j) in board else '.' for j in range(10))
                    for y in range(max(y for y,j in board),-1,-1))


states={(frozenset(),'I')}
counts=[]
for turn,(x,next_piece) in enumerate(zip('024793724','SZTLJOSLT',strict=True),1):
    states={(clear(b|m),r) for b,p in states
            for active,r in ((p,next_piece),(next_piece,p))
            for m in footprints(active,int(x)) if not b&m}
    counts.append(len(states))
    if turn>=8:
        print(turn,sorted((describe(b),r) for b,r in states))
assert counts==[1,2,5,17,6,4,1,1,3]
print('counts',counts)
for p,x in [('J',8),('J',9),('I',8),('I',9)]:
    print(p,x,sorted(describe(m) for m in footprints(p,x)))

"""Canonical rotations, left columns and the unique bottom anchor, if any."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
RULES=json.loads((ROOT/'support/guideline.json').read_bytes())['minos']
PIECES='IOTSZJL'

def geometry(p,r):
    cells=RULES[p]['coords']
    for i in range(r):
        cells=[(-x,y) for y,x in cells]
    bottom,left=map(min,zip(*cells))
    return sorted((y-bottom,x-left) for y,x in cells)

def forms():
    for i,p in enumerate(PIECES):
        seen=set()
        for r in range(4):
            b=geometry(p,r)
            if tuple(b) in seen: continue
            seen.add(tuple(b))
            for x in range(10-max(j for _,j in b)):
                hole=x+b[0][1] if b[1][0] else -1
                yield i,r,x,hole,sum(1<<(10*y+j+x) for y,j in b)

if __name__=='__main__':
    for row in forms(): print(*row)

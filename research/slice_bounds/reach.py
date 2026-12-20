"""Overapproximate moves by all rotation kicks that can pass the local tests."""
import json
from collections import deque
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SPEC = json.loads((ROOT/"../../support/guideline.json").read_text())["minos"]
HALF = [(1,0), (0,1), (-1,0), (0,-1)]
KINDS = 'ISZTLJ'


def rotations(p):
    cells = SPEC[p]["coords"]
    n = SPEC[p]["width"]
    for _ in range(4):
        yield cells
        cells = [(n-1-x,y) for y,x in cells]


def build(p,h):
    cells = list(rotations(p))
    def coords(node):
        y,x,r = node
        return frozenset((y+i,x+j) for i,j in cells[r])
    def inside(shape):
        return all(0<=x<10 and (y>=0 or (y,x)==(-1,h)) for y,x in shape)
    def mask(shape):
        return sum(1 << (10*y+x) for y,x in shape if 0<=y<3)
    def edges(node):
        y,x,r = node
        yield y-1,x,r
        yield y,x+1,r
        yield y,x-1,r
        for d,sign in [(1,'>'),(-1,'<'),(2,'')]:
            end = (r+d)%4
            kicks = SPEC[p]['kicks'][sign+str(end)] if sign else [(0,0),HALF[r]]
            earlier = []
            for dy,dx in kicks:
                t = (y+dy,x+dx,end)
                shape = coords(t)
                if not inside(shape):
                    continue
                # A previous candidate lying wholly in the union of the two
                # empty poses cannot collide, so this later kick is impossible.
                free = coords(node)|shape
                if not any(e<=free for e in earlier):
                    yield t
                earlier.append(shape)

    # All poses with origin >=3 have no tracked cells. A step reduces
    # the origin by at most two. Admit every starting pose at 3 and 4.
    q = deque()
    labels = {}
    def insert(t,mark):
        group = labels.setdefault(t,set())
        if any(m & mark == m for m in group):
            return
        group.difference_update([m for m in group if m & mark == mark])
        group.add(mark)
        q.append((t,mark))
    for y in (3,4):
        for x in range(-3,10):
            for r in range(4):
                if inside(coords((y,x,r))):
                    insert((y,x,r),0)
    graph = {}
    while q:
        node,mark = q.popleft()
        if mark not in labels[node]:
            continue
        if node not in graph:
            graph[node] = [(t,mask(coords(t))) for t in edges(node)
                           if t[0]<3 and inside(coords(t))]
        for t,m in graph[node]:
            insert(t,mark|m)
    end = {}
    for n,marks in labels.items():
        if (-1,h) in coords(n):
            end.setdefault(mask(coords(n)),set()).update(marks)
    for m,marks in sorted(end.items()):
        assert m.bit_count()==3
        keep = sorted(x for x in marks if not any(y!=x and x&y==y for y in marks))
        yield m,keep


def make():
    table = [(h,KINDS.index(p),m,marks) for h in range(10) for p in KINDS
             for m,marks in build(p,h)]
    assert len(table)==88
    return table


if __name__=="__main__":
    t = make()
    with open(sys.argv[1],"w") as f:
        for h,p,m,marks in t:
            print(h,p,m,len(marks),*marks,file=f)
    print(f'{len(t)} residues, {sum(m not in r for h,p,m,r in t)} constrained')

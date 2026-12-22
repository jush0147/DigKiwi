"""Verify the finite free-flight lemma for support/guideline.json and Jstris 180.
y is origin minus highest allowed occupied row. No soft or hard drop here."""
import json
from collections import Counter
from pathlib import Path
rules=json.loads(Path('../../support/guideline.json').read_text())
extra=[(1,0),(0,1),(-1,0),(0,-1)]

def orientations(p):
    a=rules['minos'][p]
    w=a['width']
    cells=a['coords']
    poses={}
    for d in range(4):
        for x in range(-w,10):
            land=[(i,x+j) for i,j in cells]
            if all(0<=j<10 for _,j in land):poses[x,d]=land
        cells=[(w-1-j,i) for i,j in cells]
    return poses

def closure(p,h,row,start=None,check=True):
    s=rules['minos'][p]
    poses=orientations(p)
    # Mark invalid only for a wall or the top mask; lower rows are empty.
    def valid(y,x,d):
        return (x,d) in poses and all(y+i!=0 or not row>>j&1 for i,j in poses[x,d])
    queue=[start if start is not None else (h,s['spawn'][1],0)]
    seen=set(queue)
    assert valid(*queue[0])
    def add(v):
        if v not in seen:
            queue.append(v)
            seen.add(v)
    for y,x,d in queue:
        assert h<=y<=h+3
        for dx in [-1,1]:
            if valid(y,x+dx,d):add((y,x+dx,d))
        for delta in [-1,1,2]:
            e=(d+delta)%4
            order=([(0,0)] if p=='O' else
                   [(0,0),extra[d]] if delta==2 else
                   s['kicks'][('>' if delta==1 else '<')+str(e)])
            for dy,dx in order:
                if valid(y+dy,x+dx,e):
                    # Deliberately discard the whole rotation at the first
                    # apparently successful kick below the test plane.
                    # Lower rows could matter only to such discarded edges.
                    if h==1:assert y+dy==1
                    if y+dy<h:break
                    add((y+dy,x+dx,e))
                    break
    targets={(h,x,d) for x,d in poses if valid(h,x,d)}
    if not check:return seen
    assert targets<=seen,(p,h,row,targets-seen)
    return len(targets),len(seen)


def support(p,row):
    poses=orientations(p)
    h=-1 if p=='I' else 0
    # Try to rest with the origin exactly at the spawn height of a board
    # of total height 19, by dropping from above the ceiling of the pile.
    for (x,d),shape in sorted(poses.items(),key=lambda pair:pair[0][1]):
        if any(i+h<0 or (i+h==0 and row>>j&1) for i,j in shape):continue
        if not any(i+h==1 and row>>j&1 for i,j in shape):continue
        # d=0 can slide freely. For the other orientations recheck every kick.
        if d==0 or (h,rules['minos'][p]['spawn'][1],0) in closure(p,h,row,(h,x,d),False):
            return d
    raise AssertionError((p,row))

if __name__=='__main__':
    for p in 'IJLOSTZ':
        origin,j=rules['minos'][p]['spawn']
        assert origin==(17 if p=='I' else 18)
        assert min(i for i,x in orientations(p)[j,0])+origin==19
        k,n=closure(p,1,0)
        assert k==n
        bins=Counter(closure(p,0,row) for row in range(1024))
        back=Counter(support(p,row) for row in range(1,1024))
        print(p,'open',k,'reached valid zero-level poses',sum(a*v for (a,b),v in bins.items()),
              'support witnesses by rotation',dict(back))
    # I begins with origin -1 at total height 19. A 180 over any top
    # blocker tries d=2 at -1 (collision), then at 0 (always free).
    # The reverse 180 at origin 0 is free without a kick.
    poses=orientations('I')
    for row in range(1,1024):
        x=next(x for x in range(7) if row&(15<<x))
        assert min(i for i,j in poses[x,0])==2 and min(i for i,j in poses[x,2])==1
        assert extra[0]==(1,0)
    print('I 180 bridge',1023)

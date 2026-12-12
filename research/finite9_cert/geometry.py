"""Finite cheese, bottom-up coordinates. No hidden source or baseline score."""
from functools import lru_cache

FULL = 1023
SHAPES = dict(I="####", O="##/##", T="###/.#.", J="###/#..",
              L="###/..#", S="##./.##", Z=".##/##.")


def templates(shape, dig):
    cells = [(x,y) for y,row in enumerate(shape.split("/"))
             for x,v in enumerate(row) if v=="#"]
    result = set()
    for _ in range(4):
        floor = min(y for x,y in cells)
        low = [x for x,y in cells if y==floor]
        if not dig or len(low)==1:
            origin = low[0] if dig else min(x for x,y in cells)
            result.add(tuple(sorted((x-origin,y-floor) for x,y in cells)))
        cells = [(-y,x) for x,y in cells]
    return sorted(result)


DIG = {p:templates(shape,True) for p,shape in SHAPES.items()}
PREP = {p:templates(shape,False) for p,shape in SHAPES.items()}


def state(o):
    rows = o["board_bottom_up"]
    g = o["garbage"]
    assert 1<=g<=9 and not o["deadline"].strip()
    assert all(len(row)==10 for row in rows)
    assert all(r.count("G")==9 and r.count(".")==1 for r in rows[:g])
    holes = tuple(row.index(".") for row in rows[:g][::-1])
    assert all(a!=b for a,b in zip(holes,holes[1:]))
    assert all("G" not in r for r in rows[g:])
    cap = tuple(sum((v!=".")<<x for x,v in enumerate(r)) for r in rows[g:])
    assert FULL not in cap
    return holes,cap


def placements(cap, piece, hole, dig):
    for shape in (DIG if dig else PREP)[piece]:
        xs = [hole] if dig else range(10-max(x for x,y in shape))
        for x in xs:
            if dig and any(not 0<=x+dx<10 for dx,dy in shape):
                continue
            for y in ([-1] if dig else range(len(cap)+1)):
                # y=0 is always allowed in the relaxation, even over a hole.
                if y>0 and not any(y+dy<=len(cap) and cap[y+dy-1]&(1<<(x+dx))
                                   for dx,dy in shape):
                    continue
                rows = list(cap)+[0]*4
                for dx,dy in shape:
                    if y+dy==-1:
                        continue
                    bit = 1<<(x+dx)
                    if rows[y+dy]&bit:
                        break
                    rows[y+dy] |= bit
                else:
                    while rows and not rows[-1]:
                        rows.pop()
                    yield tuple(r for r in rows if r!=FULL)


def sources(q,h):
    yield False,q[0],q[1:],h
    if h:
        yield True,h,q[1:],q[0]
    else:
        yield True,q[1],q[2:],q[0]


class Limit(Exception):
    pass


def solve(o, realize, limit=100000, *, scenario="", max_prep=2, root=None):
    """Return bounds without consulting the actual continuation, even to stop early."""
    holes,cap = state(o)
    g = len(holes)
    queue = o["current_and_next_five"]
    assert len(queue)==6
    assert len(scenario)<=2 and all(c in SHAPES for c in scenario)
    queue += scenario
    known = len(queue)-int(o["hold"] is None)
    result = dict(lower=g, nodes=0, hits=0, dig_edges=0, prep_edges=0,
                  excluded=[], blocked=0, status="UNKNOWN")
    banned = set()

    def search(w):
        @lru_cache(None)
        def visit(i,board,q,held,left):
            if result["nodes"]>=limit:
                raise Limit
            result["nodes"] += 1
            if i==g:
                return ()
            for dig in ([True,False] if left else [True]):
                nxt = i+int(dig)
                for swap,p,rest,h in sources(q,held):
                    for after in placements(board,p,holes[i],dig):
                        result["dig_edges" if dig else "prep_edges"] += 1
                        if root is not None and i==0 and left==w:
                            masks = tuple(FULL^(1<<c) for c in reversed(holes[nxt:]))+after
                            if (swap,masks)!=(root["swap"],tuple(root["masks"])):
                                continue
                        edge = (i,board,p,nxt,after)
                        if edge in banned:
                            continue
                        path = visit(nxt,after,rest,h,left-int(not dig))
                        if path is not None:
                            masks = tuple(FULL^(1<<c) for c in reversed(holes[nxt:]))+after
                            return ((edge,dict(swap=swap,piece=p,masks=masks,g=g-nxt)),)+path
            return None
        try:
            return visit(0,cap,queue,o["hold"],w)
        finally:
            result["hits"] += visit.cache_info().hits
            visit.cache_clear()

    for w in range(max_prep+1):
        if g+w>known:
            return dict(result,reason="preview")
        if g+max(3,len(cap))+4*w>=20:
            return dict(result,reason="height")
        while True:
            try:
                path = search(w)
            except Limit:
                return dict(result,reason="node_limit")
            if path is None:
                if banned:
                    # Failed realization never justifies moving the lower bound.
                    return dict(result,reason="unrealized")
                result["excluded"].append(g+w)
                result["lower"] = g+w+1
                break
            assert len(path)==result["lower"]==g+w
            targets = [t for edge,t in path]
            proof = realize(o,targets)
            if "route" in proof:
                assert len(proof["route"])==g+w
                return dict(result,status="MATCH",route=proof["route"],targets=targets)
            banned.add(path[proof["blocked"]][0])
            result["blocked"] += 1
            if len(banned)>=8:
                return dict(result,reason="reach_limit")
    return dict(result,reason="prep_limit")

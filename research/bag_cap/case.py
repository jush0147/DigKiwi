"""Small second implementation of the projection. Only this public, occupied-Hold case."""
from functools import lru_cache
from pathlib import Path
import json

# From the reproducible V2 Wide trace 12156953420883861284 at spawn 114.
OBS = dict(current="T", hold="O", next=list("JLIIO"), locked=114, remaining=40,
           garbage_rows=9, rows=[991,895,1007,1015,1007,1019,511,991,1022,798]+[0]*10)
FULL = 1023
BAG = "IJLOSTZ"


def build():
    shapes = {}
    for p, d in json.loads(Path("support/guideline.json").read_text())["minos"].items():
        coords, shapes[p] = d["coords"], set()
        for _ in range(4):
            y, x = map(min, zip(*coords))
            cells = [(a-y, b-x) for a,b in coords]
            for dx in range(10-max(b for _,b in cells)):
                shapes[p].add(tuple(sorted((a,b+dx) for a,b in cells)))
            coords = [(b,-a) for a,b in coords]
    return {p:sorted(shapes[p]) for p in BAG}


SHAPES = build()


def placements(p, cap, hole):
    # Cell-wise collision and support. The virtual top garbage row is y=-1.
    board = (FULL ^ (1 << hole),) + cap
    for y in range(-1, len(cap)):
        for shape in SHAPES[p]:
            cells = [(a+y+1,b) for a,b in shape]
            if any(a < len(board) and (board[a] >> b) & 1 for a,b in cells):
                continue
            if not any(a == 0 or a > len(board) or (board[a-1] >> b) & 1 for a,b in cells):
                continue
            after = list(board)
            for a,b in cells:
                if a < len(after):
                    after[a] |= 1 << b
            assert (after[0] == FULL) == (y == -1)
            yield y, tuple(r for r in after[1:] if r != FULL), cells
    yield len(cap), cap, []


def upper(b, hold, q, mask):
    # Recompute from scratch. Never charge a non-O penalty incrementally.
    stream = hold + q
    while len(stream) < b+1:
        stream += "".join(sorted(mask, key=lambda p:p=="O"))
        mask = BAG
    return min(b, sum(p!="O" for p in stream[:b+1]))


def solve(obs, target, wild):
    g = obs["garbage_rows"]
    holes = [(FULL ^ r).bit_length()-1 for r in obs["rows"][:g][::-1]]
    q = obs["current"] + "".join(obs["next"])
    tail = (obs["locked"] + 1 + len(q)) % 7
    mask = "".join(p for p in BAG if not tail or p not in q[-tail:])
    b = target-obs["locked"]
    assert obs["hold"] and upper(b,obs["hold"],q,mask) >= obs["remaining"]

    @lru_cache(maxsize=None)
    def search(b, held, q, mask, i, cap):
        if upper(b,held,q,mask) < obs["remaining"]-i:
            return None
        if i == len(holes) or len(cap)<3:
            return []
        if not q:
            for token in mask:
                for c in (BAG.replace("O","") if wild and token != "O" else token):
                    path = search(b,held,c,mask.replace(token,"") or BAG,i,cap)
                    if path is not None:
                        return path
                if wild and token != "O":
                    # The other non-O tokens are interchangeable in this arm.
                    if "O" in mask:
                        return search(b,held,"O",mask.replace("O","") or BAG,i,cap)
                    break
            return None
        for p,h in ((q[0],held),(held,q[0])):
            for y,after,cells in placements(p,cap,holes[i]):
                path = search(b-1,h,q[1:],mask,i+int(y==-1),after)
                if path is not None:
                    return [dict(current=q[0], piece=p, dig=y==-1, cells=cells)] + path
        return None

    path = search(b,obs["hold"],q,mask,0,tuple(obs["rows"][g:g+11]))
    return dict(mask=mask, holes=holes, states=search.cache_info().currsize,
                upper=upper(b,obs["hold"],q,mask), path=path)


if __name__ == "__main__":
    result = {name:solve(OBS,159,wild) for name,wild in (("bag",False),("wild",True))}
    assert result["bag"]["path"] is None
    assert sum(s["dig"] for s in result["wild"]["path"]) == 9
    print(json.dumps(result, separators=(",",":")))

"""All supported geometries between prescribed caps in the second part."""
from functools import cache
import json

from geometry import FORMS, FULL, full

# Boundaries after locks 13, 20, ..., 111 and 115. Bottom row first.
STAGES = [(), (895, 13), (511, 7, 3), (975, 399, 3), (864, 96, 96)] * 2 + [
    (), (895, 13), (511, 7, 3), (822,), (63, 24), ()]
UNIQUE = (0, 1, 2, 3, 4, 12, 13, 14)


def pack(rows):
    return sum(x << (10*i) for i, x in enumerate(rows))


def clear(m):
    for s in (20, 10, 0):
        if (m >> s) & FULL == FULL:
            m = (m & ((1 << s)-1)) | (m >> (s+10) << s)
    return m


def token(move, h, mask):
    # Ordinary O placements encode their bottom row instead of rotation.
    if h:
        return move
    return "O" + str((mask.bit_length()-1)//10-1) + move[2]


TILES = [(bit, token(m, h, mask), h, mask, sup) for bit, m, h, mask, sup in FORMS]
LOOKUP = {m: (h, mask) for _, m, h, mask, _ in TILES}
assert len(LOOKUP) == len(FORMS)


@cache
def children(cap):
    out = []
    for bit, m, h, mask, support in TILES:
        if cap & mask or (support and not cap & support):
            continue
        out.append((bit, m, h, clear(cap | mask), full(cap | mask)))
    return out


def routes(j):
    start, end = STAGES[j:j+2]
    target = pack(end)
    size = 4 if j == 14 else 7

    @cache
    def viable(cap, pieces):
        if pieces.bit_count() == 7-size:
            return cap == target
        return any(viable(n, pieces ^ bit) for bit, _, h, n, _ in children(cap)
                   if pieces & bit and (h or size == 7))

    def walk(cap, pieces, holes="", moves="", refill=-1):
        if len(moves) == 3*size:
            assert cap == target
            yield holes, moves, refill
            return
        for bit, move, h, n, cleared in children(cap):
            if not pieces & bit or (h and holes.endswith(h)) or (not h and size == 4):
                continue
            if viable(n, pieces ^ bit):
                r = len(holes) if not h and not cleared else refill
                yield from walk(n, pieces ^ bit, holes+h, moves+move, r)

    yield from walk(pack(start), 127)
    viable.cache_clear()


def geometry():
    data = {}
    for j in UNIQUE:
        start, end = STAGES[j:j+2]
        data[j] = []
        for holes, moves, refill in routes(j):
            cap = pack(start)
            blocked = []
            for i in range(0, len(moves), 3):
                mv = moves[i:i+3]
                h, mask = LOOKUP[mv]
                assert not cap & mask
                shadow = cap | cap >> 10 | cap >> 20 | cap >> 30 | cap >> 40
                if shadow & mask or (h and shadow & (1 << int(h))):
                    blocked.append(f"{cap}-{mv}-{h or '0'}")
                cap = clear(cap | mask)
            assert cap == pack(end)
            data[j].append([holes, moves, refill, blocked])
    return data


if __name__ == "__main__":
    print(json.dumps(geometry(), separators=(",", ":")))

"""A causal first-bag rule and its exhaustive finite certificates."""
from itertools import permutations
from pathlib import Path
import sys
from construct import BAG, hole
from replay import drop, FULL

SECOND = "OISZJTL"
BRIDGE = "I19 S15 Z17 J16 T20 L23".split()
TEMPLATES = {
    "J": "I12 J23 L30 O03 S18 T10 Z16",
    "L": "I12 J10 L23 O03 S18 T30 Z16",
}
KEY = dict(Hold="H", CCW="<", CW=">", Rot180="2", Left="l", Right="r", HD="!")


def opening(visible):
    """Current + Next-5 at spawn 1 determine the last member by exclusion."""
    bag = visible + (set(BAG+"O")-set(visible)).pop()
    first, late = sorted("JL", key=bag.index)
    order = bag.replace(late, "")
    if order.index("O") < order.index(first):
        order = order.replace("O", "").replace(first, first+"O")
    by_piece = {s[0]: s for s in TEMPLATES[first].split()}
    moves = [by_piece[p] for p in order + late] + BRIDGE
    return moves, "".join(map(hole, moves))


def certificate(bag):
    moves, holes = opening(bag[:6])
    assert holes[6:] == "967613"
    stream = holes + "023795795"  # first nine holes of the shared suffix
    assert all(a != b for a, b in zip(stream, stream[1:]))
    tape = bag + SECOND
    hold = None
    d, g, cap = 0, 9, []
    encoded = []
    for i, move in enumerate(moves):
        pos = i+int(bool(hold))
        current = tape[pos]
        swap = current != move[0]
        # If the last two pieces are both O, they are interchangeable.
        if swap:
            hold, current = current, hold or tape[pos+1]
        assert current == move[0]
        rows = [FULL ^ (1 << int(h)) for h in stream[d:d+g][::-1]]
        rows += cap + [0]*(20-g-len(cap))
        encoded.append("".join(KEY[k] for k in drop(rows, move, swap)))
        dig = int(rows[g-1] == FULL)
        assert dig == (current != "O")
        cap = [v for v in rows[g:] if v and v != FULL]
        g = 9 if FULL not in rows else max(3, g-dig)
        d += dig
        if i == 6:
            assert d == 6 and cap == [415, 31]
    assert (d, g, cap, hold) == (12, 3, [], "O")
    return holes[:6], "".join(encoded)


def write(directory):
    distinct = set()
    with (directory/"openings.tsv").open("w") as f:
        print("bag", "six_holes", "keys_13", sep="\t", file=f)
        for chars in permutations(sorted(BAG+"O")):
            bag = "".join(chars)
            h, keys = certificate(bag)
            distinct.add(h)
            print(bag, h, keys, sep="\t", file=f)
    print("5040 openings,", len(distinct), "distinct six-hole words")


if __name__ == "__main__":
    write(Path(sys.argv[1]))

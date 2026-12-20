"""Hold-compatible locked orders and the incidence matrix on six-hole words."""
from collections import defaultdict
from itertools import permutations
from geometry import PIECES, paths

BAGS = ["".join(b) for b in permutations(PIECES) if not "".join(b).startswith(("SZ", "ZS"))]
ALL = (1 << len(BAGS))-1


def orders(bag):
    states = [("", bag[0])]
    for p in bag[1:]:
        states = [(prefix+a, b) for prefix, hold in states for a, b in ((p, hold), (hold, p))]
    return [prefix+h for prefix, h in states]


def incidence():
    supply = defaultdict(int)
    for i, bag in enumerate(BAGS):
        for order in orders(bag):
            supply[order] |= 1 << i
    covers, witnesses = defaultdict(int), defaultdict(dict)
    for holes, moves, straight in paths():
        assert straight
        order = moves[::3]
        covers[holes] |= supply[order]
        witnesses[holes][order] = moves
    return covers, witnesses


def certify(folder):
    from bridge import bridges
    from geometry import TARGET
    back = bridges()
    assert len(back) == 175
    # Above row 2 only O can have left any cells. At lock 7 their
    # surviving slices must be two adjacent cells in the same columns.
    high = {0} | {v << x for x in range(9) for v in (3, 3 | (3 << 10))}
    possible = [m for m in back if m >> 30 in high]
    assert len(possible) == 21
    for m in possible:
        assert m.bit_count() in (12, 22)
        if m != TARGET:
            assert not any(paths((m, 127, m.bit_count() == 12)))
    assert back[TARGET] == [("I19S15Z17J16T20L23", True)]
    covers, moves = incidence()
    by_order = defaultdict(list)
    for h, options in sorted(moves.items()):
        word, = {order.replace("O", "") for order in options}
        last = word[-1]
        assert last in "JL"
        first = "J" if last == "L" else "L"
        i = word.index(first)
        assert set(options) == {word[:t]+"O"+word[t:] for t in range(i+1, 7)}
        by_order[word].append(h)

    # A packing of 240 bags with pairwise disjoint compatible word sets,
    # and one six-hole string for each that together cover every allowed bag.
    packed, union = set(), 0
    with (folder/"minimum.tsv").open("w") as f:
        print("forced_bag", "dig_order", "chosen", "coverage", "equivalents", sep="\t", file=f)
        for i, bag in enumerate(BAGS):
            if bag[0] != "O" or abs(bag.index("J")-bag.index("L")) != 1:
                continue
            pos = max(bag.index("J"), bag.index("L"))
            word = bag[1:pos]+bag[pos+1:]+bag[pos]
            hs = by_order[word]
            assert sorted(h for h, mask in covers.items() if mask >> i & 1) == hs
            assert not packed.intersection(hs)
            packed.update(hs)
            union |= covers[hs[0]]
            print(bag, word, hs[0], covers[hs[0]].bit_count(), ",".join(hs[1:]), sep="\t", file=f)
    assert packed == set(covers) and len(by_order) == 240 and union == ALL
    assert len(set(covers.values())) == 240
    stats = dict(backward=len(back), height_possible=len(possible), joined=1,
                 geometries=sum(map(len, moves.values())), six_words=len(covers),
                 forced_classes=len(by_order), bag_word_pairs=sum(m.bit_count() for m in covers.values()))
    assert stats["geometries"] == 4368 and stats["bag_word_pairs"] == 129120
    return covers, moves, stats

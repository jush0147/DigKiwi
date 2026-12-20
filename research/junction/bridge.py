"""Restore complete rows before each dig, without fixing the cap at lock 7."""
from collections import defaultdict
from geometry import FORMS, insert, full, FULL


def restored(cap, mask):
    indices = [y for y in range(3) if mask & (FULL << (10*y))]
    for comb in range(1 << len(indices)):
        m = cap
        for j, y in enumerate(indices):
            if comb >> j & 1:
                m = insert(m, y)
        if m & mask == mask and not full(m ^ mask):
            yield m ^ mask


def bridges():
    ends = {0: [("", True)]}
    for i, (p, h) in enumerate(zip("ISZJTL"[::-1], "967613"[::-1]), 1):
        prev = defaultdict(list)
        for c, tails in ends.items():
            for _, move, hole, mask, _ in FORMS:
                if move[0] != p or hole != h:
                    continue
                for old in restored(c, mask):
                    if old.bit_count() > 40 - 3*i or old.bit_length() > 50:
                        continue
                    shadow = old | (old >> 10) | (old >> 20) | (old >> 30) | (old >> 40)
                    clear = not (shadow & (mask | (1 << int(h))))
                    prev[old].extend((move+tail, clear and hd) for tail, hd in tails)
        ends = prev
    return ends

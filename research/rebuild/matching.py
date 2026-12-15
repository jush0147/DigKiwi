"""Two-hole assignment using the existing contour, hand and supply mask."""

from pathlib import Path

from balance import READ, brain

KINDS = ("hall", "lanes", "exchange", "landings")
SHAPES = (0, 2, 3, 4, 5, 6)
SLOTS = [
    6,
    8,
    13,
    17,
    19,
    23,
    26,
    32,
    42,
    48,
    53,
    55,
    56,
    61,
    63,
    34,
    12,
    51,
    15,
    18,
    1,
]
OUTPUTS = [i for i in range(32) if i not in READ]


def fits(p, left, right):
    # Local contour tests for the canonical one-cell tip.
    # Ignore wider alternative orientations and setups, and do not try to
    # predict the second contour after the first piece locks.
    return {
        0: True,
        2: min(left, right) == 0,
        3: left == 0,
        4: right == 0,
        5: right <= 1,
        6: left <= 1,
    }[p]


def make(base, plan=()):
    assert base in KINDS and not plan
    src = brain.parent_weights()
    if base == "hall":
        src = brain.make(src, "contours", 0.80)
    if base == "lanes":
        src = (
            Path(__file__).resolve().parents[2] / "models/spatial_bc4_m5005.txt"
        ).read_bytes()
    a = [list(map(float, r.split())) for r in src.decode().splitlines()[1:]]
    if base == "landings":
        # Keep the linear prior alone. The assignment network supplies
        # the entire nonlinear term in this version.
        for row in a[5:]:
            row[:] = [0] * len(row)
    for i in SLOTS:
        for row in a[5:470]:
            row[i] = 0
        a[471 + i] = [0] * 32
    for j in OUTPUTS:
        for row in a[470:535]:
            row[j] = 0
        a[536][j] = 0

    for hole in range(2):
        for pos, piece in enumerate(SHAPES):
            i = SLOTS[hole * 6 + pos]
            # A valid stencil passes the hand + mask multiplicity (0,1,2).
            a[5][i] = -3
            a[6 + 166 + piece][i] = 1
            a[6 + 173 + piece][i] = 1
            for l in range(4):
                for r in range(4):
                    if fits(piece, l, r):
                        a[6 + 249 + 16 * hole + l * 4 + r][i] = 3
            if base == "lanes" and hole == 0 and piece in (3, 4, 5, 6):
                # Conservative lane test: leave one cell to either side
                # clear when the next open hole is adjacent.
                a[6 + 304][i] = -3
    for pos, piece in enumerate(SHAPES):
        i = SLOTS[15 + pos]
        a[5][i] = -1
        a[6 + 166 + piece][i] = 1
        a[6 + 173 + piece][i] = 1
    # Both open, first open, and a potential simultaneous skim.
    a[6 + 185][SLOTS[12]] = 1
    a[6 + 183][SLOTS[13]] = 1
    a[6 + 361][SLOTS[14]] = 1

    def rule(n, price, bias, weights):
        j = OUTPUTS[n]
        a[470][j] = bias
        a[536][j] = price
        for k, w in weights.items():
            a[471 + SLOTS[k]][j] = w

    first = {i: -1 for i in range(6)}
    second = {i: -1 for i in range(6, 12)}
    rule(0, 0.74, 0, {**first, 13: 1})
    rule(1, 0.48, 0, {**second, 12: 1})
    # 2A_i+2B_i - other - 3 is 1 iff each side's sole option is the
    # same singleton. Additional copies are handled by the companion unit.
    for i in range(6):
        w = {**first, **second, i: 2, i + 6: 2, 15 + i: -6}
        rule(2 + i, 0.72, -3, w)

    rule(14, -0.33, 0, {12: 1.5, 14: 1})
    if base == "exchange":
        rule(15, -0.24, -1, {**{i: 1 for i in range(6)}, 14: 1})
        rule(16, 0.32, 0, {12: 2, 0: -2, 6: -2, **{k: -1 for k in range(1, 6)}})
    if base == "landings":
        rule(15, 0.5, 1, {13: -1, 14: -1})
        rule(16, -0.24, 0, dict.fromkeys(range(1, 6), 1))
        rule(17, -0.15, 0, dict.fromkeys(range(7, 12), 1))
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in a)
    ).encode()

"""Bounded endgame costs for the last visible garbage and its approach."""

from balance import brain
from pressure import INPUTS, SINKS

# Pairs of necessary conditions, plus a credit if one move can resolve both.
# Index 0 is the countdown veto. Indices 1..14 are local tests below.
RULES = {
    "rescue": [(2, 1, {1: 2, 2: 1, 6: -2, 7: -2}), (1, 1, {3: 2, 4: 1, 8: -2, 9: -1})],
    "runway": [(2, 0, {10: 1, 11: 1, 5: -1, 9: -1}), (2, 0, {3: 1, 12: 2, 6: -1})],
    "squeeze": [
        (1, 0, {1: 1, 4: 1, 8: -1}),
        (1, 0, {2: 1, 10: 1, 5: -2}),
        (1, 0, {13: 1, 14: 1, 7: -1}),
    ],
    "spill": [
        (1, 0, {14: 1, 2: 1, 6: -2}),
        (2, 0, {1: 2, 3: 1, 9: -1}),
        (1, 0, {4: 2, 12: 1, 5: -1}),
    ],
    "stride": [(2, 0, {1: 1, 10: 1, 8: -1}), (1, 0, {3: 1, 12: 1, 9: -2})],
    "light": [(1, 0, {2: 1, 13: 1, 14: 1, 7: -2}), (1, 0, {11: 2, 4: 1, 5: -2})],
    "path": [
        (1, 0, {1: 2, 3: 1, 7: -1}),
        (1, 0, {3: 1, 4: 1, 6: -1}),
        (1, 0, {12: 1, 11: 1, 5: -1}),
    ],
    "drill": [
        (1, 0, {1: 3, 2: 2, 6: -3}),
        (1, 0, {10: 1, 11: 1, 5: -1}),
        (1, 0, {4: 2, 12: 2, 8: -1}),
    ],
}


def make(base, plan):
    limit = {"approach": 22, "close": 12}[base]
    assert len(plan) == 1
    src = brain.make(brain.parent_weights(), "contours", 0.8)
    a = [list(map(float, r.split())) for r in src.decode().splitlines()[1:]]
    for i in INPUTS:
        for row in a[5:470]:
            row[i] = 0
        a[471 + i] = [0] * 32
    for j in SINKS[:3]:
        for row in a[470:535]:
            row[j] = 0
        a[536][j] = 0.25
    a[5][INPUTS[0]] = 16 * (a[0][0] - limit - 0.5)
    a[380][INPUTS[0]] = 16 / a[1][0]
    # Blocked first, hanging cover, blocked second, I demand,
    # I supply, one-skim repair, skim, hand fit, chain, no hand fit,
    # incompatible hand, narrow first, no O landing, high cover.
    detectors = [
        (1, {183: -1}),
        (0, {306: 1, 307: 1}),
        (1, {184: -1, 298: 1}),
        (0, {336: 1, 337: 1, 363: 1, 364: 2}),
        (0, {166: 1, 173: 1}),
        (0, {300: 1, 303: 1}),
        (0, {361: 1}),
        (0, {333: 1}),
        (-1, {185: 1, 289: 1}),
        (0, {309: 1}),
        (0, {334: 1, 335: 1}),
        (0, {330: 1, 331: 1}),
        (0, {311: 1}),
        (0, {283: 1, 284: 2, 296: 1}),
    ]
    for idx, (bias, bits) in zip(INPUTS[1:], detectors, strict=True):
        a[5][idx] = bias
        for k, w in bits.items():
            a[6 + k][idx] = w
    for j, (gain, threshold, terms) in zip(SINKS, RULES[plan[0]]):
        a[470][j] = -threshold
        a[471 + INPUTS[0]][j] = -16
        for k, w in terms.items():
            a[471 + INPUTS[k]][j] = gain * w
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in a)
    ).encode()

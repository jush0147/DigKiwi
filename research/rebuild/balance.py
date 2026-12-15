"""Replace weak pathways by bounded, signed piece-cost comparators."""

import sys
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hidden"))
import brain

sys.path.pop(0)

BASES = ("compact", "project", "clearance")
CUTS = tuple(range(87, 6, -5))
# Each comparator has a neutral response of 3. Its cost ranges from -3/4 to
# +3/4 of a piece, before the runner's final saturation.
TESTS = {
    "neutral": {},
    "pass": {"chain": -2, "third": -1.5, "snag": 2},
    "heal": {"repair": -2, "buried": 2, "pad": -0.75},
    "shaft": {"demand": 1.5, "tool": -2, "snag": 1},
    "next": {"second": -2, "third": -1, "buried": 0.75},
    "exit": {"cap": 2, "repair": -2, "double": -2},
    "bank": {"tool": -2, "demand": 1, "pad": 1.5},
    "run": {"ready": -1.5, "chain": -1.5, "cap": 1},
    "drain": {"mass": 1, "double": -1.5, "pad": -0.75},
    "pair": {"pad": -2, "badO": 3, "repair": -1},
    "bypass": {"snag": 2, "ready": -0.75, "second": -0.75},
    "compact": {"buried": 1, "mass": 0.5, "repair": -1.5},
    "liquid": {"double": -2.5, "buried": 1.25, "third": -0.75},
    "reserve": {"badO": 1.5, "demand": 1.5, "tool": -1.5},
    "risk": {"snag": 2, "cap": 1.5, "third": -0.75},
    "tempo": {"ready": -2, "cap": 2, "repair": 1},
}
MENUS = (
    ("neutral", "pass", "heal", "shaft"),
    ("next", "exit", "bank", "run"),
    ("drain", "pair", "bypass", "compact"),
    ("liquid", "reserve", "risk", "tempo"),
)
# Largest hidden-unit effects on the prior independent J1 probe, in source order.
KEEP = sorted(
    (
        25,
        40,
        29,
        2,
        58,
        62,
        35,
        7,
        31,
        10,
        52,
        54,
        5,
        44,
        27,
        38,
        16,
        39,
        20,
        37,
        4,
        47,
        21,
        46,
        11,
        60,
        45,
        14,
        22,
        36,
        43,
    )
)
READ = sorted((0, 1, 12, 30, 3, 9, 10, 22, 25, 29, 19, 4, 14))


@cache
def original(base):
    src = brain.parent_weights()
    if base == "compact":
        src = brain.make(src, "contours", 0.8)
    elif base == "project":
        src = brain.make(src, "contrast", 0.8)
    else:
        assert base == "clearance"
    return [list(map(float, x.split())) for x in src.decode().splitlines()[1:]]


def make(base, plan):
    a = original(base)
    b = [[0.0] * len(x) for x in a]
    b[:5] = [row.copy() for row in a[:5]]
    if base == "clearance":
        # Replace the two separate empty-column charges by the joint cover.
        for j, cost in {30: 0, 37: 0, 45: 0.03, 46: 0.10, 68: 0.75, 69: 0.25}.items():
            b[4][j] = cost / b[1][j]
    for row in range(5, 470):
        for i, old in enumerate(KEEP):
            b[row][i] = a[row][old]
    for j, out in enumerate(READ):
        b[470][j] = a[470][out]
        b[536][j] = a[536][out]
        for i, old in enumerate(KEEP):
            b[471 + i][j] = a[471 + old][out]
    # Collapse almost always active second-layer units into two linear
    # half-waves in the projection variant.
    if base == "project":
        linear = [j for j in range(len(READ)) if READ[j] in (9, 10, 14, 25, 29)]
        for row in range(470, 535):
            t = sum(b[row][j] * b[536][j] for j in linear)
            for j in linear:
                b[row][j] = 0
            b[row][linear[0]] = t
            b[row][linear[1]] = -t
        for j in linear:
            b[536][j] = 0
        b[536][linear[0]] = 1
        b[536][linear[1]] = -1
    signals = {}

    def node(name, bias=0, bits=None, dense=None):
        i = len(KEEP) + len(signals)
        assert i < 64 and name not in signals
        signals[name] = i
        b[5][i] = bias
        for bit, w in (bits or {}).items():
            b[6 + bit][i] = w
        for x, w in (dense or {}).items():
            b[380 + x][i] = w / b[1][x]
            b[5][i] += w * b[0][x]

    node("chain", bits={333: 1})
    node("snag", bits={334: 1, 336: 1, 337: 1})
    node("cap", 1, {183: -1})
    node("ready", bits={183: 1, 309: -1})
    node("repair", bits={300: 1, 303: 1})
    node("buried", bits={306: 1, 307: 1, 296: 1})
    node("pad", bits={312: 1})
    node("badO", bits={311: 1})
    node("tool", bits={166: 1, 173: 0.5})
    node("demand", bits={330: 1, 363: 1, 364: 2, 310: -1})
    node("third", -1, {185: 1, 289: 1})
    node("second", bits={184: 1})
    node("double", dense={58: 1, 59: 0.5})
    node("mass", bits={368: 1, 369: 2})
    # Half-integer separation tolerates fp32 folding of prior normalizers.
    for k, n in enumerate(CUTS):
        node(k, -16 * (n + 0.5), dense={0: 16})
    b[535][0] = a[535][0] - 0.75
    assert len(plan) <= len(CUTS) + 1
    for k in range(len(CUTS) + 1):
        j = len(READ) + k
        b[536][j] = 0.25
        b[470][j] = 3
        if k:
            b[471 + signals[k - 1]][j] = -10
        if k < len(CUTS):
            b[471 + signals[k]][j] = 10
            b[470][j] -= 60
        if k < len(plan):
            for name, weight in TESTS[plan[k]].items():
                b[471 + signals[name]][j] = weight
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in b)
    ).encode()

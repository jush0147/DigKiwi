"""Count the empty cells in obstructing rows once, then account for piece shape."""

from balance import brain
from pressure import INPUTS, SINKS

BASES = ("union", "stagger", "repay")
# One shared schedule of six independent, nonnegative cost circuits.
# At 100 rows remaining the common geometry evaluator acts alone.
CUTS = (52, 41, 31, 22, 14, 8)
# residual capacity of an individual piece consumed in the first roof,
# new work beyond the first one, blocked access, poor shape match,
# excess non-dig demand, possible refund, and an additional clean exit.
RULES = {
    "hold": (0, {}),
    "excess": (0, {0: 1, 1: 1, 5: -2}),
    "interlock": (-1, {2: 2, 3: 1, 7: 1, 6: -2}),
    "stranded": (0, {1: 1, 4: 1, 7: 1, 8: -1}),
    "amortize": (0, {0: 1, 2: 1, 5: -2, 6: -1}),
    "pin": (0, {3: 2, 7: 1, 5: -1}),
    "pace": (0, {2: 2, 4: 1, 6: -1}),
    "opening": (0, {1: 2, 3: 1, 8: -2}),
    "overload": (-2, {0: 1, 1: 1, 2: 1, 3: 1, 4: 1}),
    "turn": (0, {2: 2, 3: 2, 5: -2, 6: -2}),
    "switch": (0, {1: 1, 3: 1, 7: 1, 8: -1}),
    "pair": (0, {2: 1, 7: 2, 8: -1}),
    "skim": (0, {2: 1, 4: 2, 5: -2}),
    "flex": (0, {3: 2, 4: 1, 6: -1, 8: -1}),
    "waste": (0, {0: 1, 1: 1, 4: 1, 5: -2, 8: -1}),
    "deny": (-1, {2: 1, 3: 1, 4: 1, 7: 1}),
}
MENUS = (
    ("hold", "excess", "interlock", "stranded"),
    ("hold", "amortize", "pin", "pace"),
    ("hold", "overload", "turn", "switch"),
    ("hold", "skim", "flex", "waste"),
)


def make(base, plan):
    assert base in BASES and len(plan) <= len(CUTS)
    raw = brain.make(brain.parent_weights(), "contours", 0.8)
    a = [list(map(float, x.split())) for x in raw.decode().splitlines()[1:]]
    for i in INPUTS:
        for row in a[5:470]:
            row[i] = 0
        a[471 + i] = [0] * 32
    # Only replace positive output channels. All negative paths stay intact.
    for j in SINKS[:6]:
        assert a[536][j] > 0
        for row in a[470:535]:
            row[j] = 0
        a[536][j] = 0.25

    def wire(i, bias, bits=None, dense=None):
        idx = INPUTS[i]
        for row in a[5:470]:
            row[idx] = 0
        a[5][idx] = bias
        for k, w in (bits or {}).items():
            a[6 + k][idx] = w
        for k, w in (dense or {}).items():
            a[5][idx] += w * a[0][k]
            a[380 + k][idx] = w / a[1][k]

    for k, limit in enumerate(CUTS):
        wire(k, -16 * (limit + 0.5), dense={0: 16})
    # Dense 45 counts missing cells in rows with a block over hole one.
    # Dense 46 uses the union of the blocking rows for both holes.
    wire(6, -0.75, dense={45: 0.25})
    wire(7, 0, dense={46: 0.25, 45: -0.25})
    wire(8, 1, {183: -1, 306: 1, 307: 1})
    wire(9, 0, {309: 1, 334: 1, 336: 1, 337: 1})
    wire(10, 0, {311: 1, 295: 1, 296: 2, 369: 1})
    wire(11, 0, {300: 1, 303: 1, 361: 1})
    wire(12, 0, {333: 1, 310: 1})
    wire(13, 1, {184: -1, 298: 1, 330: 1})
    wire(14, -1, {185: 1, 289: 1, 332: 1})
    if base == "stagger":
        # Gaps in the first roof coupled to overhangs in the second.
        wire(8, 0, dense={28: 1, 72: -1, 36: 1, 73: -1})
        wire(10, 0, dense={64: 1, 66: 1})
        wire(11, 0, dense={58: 1, 60: 1, 86: 1})
        wire(13, 0, dense={43: 0.25, 44: 1})
    if base == "repay":
        # Reserve one piece to repair a roof. Value retaining different
        # possible shapes after that expense, including clean O spaces.
        wire(6, -1, dense={46: 0.25})
        wire(7, -0.5, dense={43: 0.25})
        wire(9, 1, dense={83: -1, 84: -1, 68: 1})
        wire(10, 0, dense={52: 1, 66: 1, 69: 1})
        wire(11, 0, {312: 1, 361: 1})
        wire(14, 0, dense={82: 0.3, 41: 0.2, 87: -1})
    for k, name in enumerate(plan):
        j = SINKS[k]
        bias, terms = RULES[name]
        a[470][j] = bias
        a[471 + INPUTS[k]][j] = -16
        if k + 1 < len(CUTS):
            a[470][j] -= 96
            a[471 + INPUTS[k + 1]][j] = 16
        for idx, w in terms.items():
            a[471 + INPUTS[idx + 6]][j] = w
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in a)
    ).encode()

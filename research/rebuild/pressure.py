"""Conditional nonnegative penalties. Keep the sum of negative output weights fixed."""

from balance import brain

BASES = ("blocking", "scarcity")
CUTS = (62, 56, 50, 44, 38, 32, 26, 20, 14, 8)
INPUTS = (6, 8, 13, 17, 19, 23, 26, 32, 42, 48, 53, 55, 56, 61, 63)
SINKS = (5, 11, 17, 20, 23, 26, 27, 2, 6, 7)
# Which condition forces another non-dig? A violation has a cost, but
# preventing all violations should incur no boundary cost.
TESTS = {
    "baseline": (0, (0, 0, 0, 0, 0)),
    "access": (0, (2, 1, 0, 0, -2)),
    "swap": (0, (0, 2, 1, 0, -1)),
    "supply": (0, (0, 0, 2, 1, -1)),
    "bail": (0, (2, 0, 0, 2, -3)),
    "shallow": (-1, (1, 1, 1, 1, -1)),
    "next": (0, (0, 2, 0, 0, 0)),
    "hands": (0, (0, 0, 2, 0, 0)),
    "bridge": (0, (2, 2, 0, 0, -3)),
    "safety": (-2, (2, 2, 2, 2, 0)),
    "release": (1, (1, 0, 0, 0, -2)),
    "race": (0, (2, 0, 0, 0, 0)),
    "clear": (0, (0, 0, 0, 2, -1)),
    "danger": (0, (0, 1, 2, 2, -2)),
    "twin": (-1, (2, 2, 0, 0, 0)),
    "double": (0, (1, 1, 1, 1, -3)),
}
MENUS = (
    ("baseline", "access", "swap", "supply"),
    ("bail", "shallow", "next", "hands"),
    ("bridge", "safety", "release", "race"),
    ("clear", "danger", "twin", "double"),
)


def make(base, plan):
    assert base in BASES and len(plan) <= len(CUTS)
    parent = brain.make(brain.parent_weights(), "contours", 0.8)
    rows = [list(map(float, line.split())) for line in parent.decode().splitlines()[1:]]
    b1 = rows[5]
    v = rows[536]
    for i in INPUTS:
        for row in rows[5:470]:
            row[i] = 0
        rows[471 + i] = [0] * 32
    for j in SINKS:
        for row in rows[470:535]:
            row[j] = 0
    # Preserve the negative weight sum used by the exact bound. Redistribute
    # the last three inhibitory weights to a disconnected negative unit.
    for j in SINKS:
        if v[j] < 0:
            v[31] += v[j]
        v[j] = 0.32
    for row in rows[470:535]:
        row[31] = 0
    for i, n in zip(INPUTS, CUTS):
        b1[i] = 16 * (rows[0][0] - n - 0.5)
        rows[380][i] = 16 / rows[1][0]

    def detect(k, bias, bits):
        i = INPUTS[10 + k]
        b1[i] = bias
        for bit, weight in bits.items():
            rows[6 + bit][i] = weight

    if base == "blocking":
        detect(0, 1, {183: -1, 300: -1, 303: -1, 306: 1})
        detect(1, 1, {184: -1, 298: 1, 334: 1})
        detect(2, 0, {330: 1, 336: 1, 337: 1, 166: -1, 173: -1})
        detect(3, 0, {295: 1, 296: 2, 368: 1, 369: 2})
        detect(4, 0, {333: 1, 361: 1})
    else:
        detect(0, 0, {309: 1, 335: 1, 334: 1})
        detect(1, 0, {304: 1, 289: -1, 330: 1, 298: 1})
        detect(2, 0, {311: 1, 363: 1, 364: 2, 310: -1})
        detect(3, 0, {365: 1, 307: 1, 328: 1, 327: -1})
        detect(4, -1, {185: 1, 289: 1, 333: 1})
    for k, j in enumerate(SINKS):
        bias, weights = TESTS[plan[k] if k < len(plan) else "baseline"]
        rows[470][j] = bias
        rows[471 + INPUTS[k]][j] = -16
        if k + 1 < len(CUTS):
            rows[470][j] -= 96
            rows[471 + INPUTS[k + 1]][j] = 16
        for i, w in zip(INPUTS[10:], weights):
            rows[471 + i][j] = w
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in rows)
    ).encode()

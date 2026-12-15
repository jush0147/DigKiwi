"""Assemble a BC4 V5 network from empty matrices. No saved coefficients required."""

# Dense coordinates are expressed in cells or pieces, sparse coordinates in bits.
# Power-of-two scales keep integer tests exact through the runner's +/-3 clip.
CUTS = (82, 74, 66, 58, 50, 42, 34, 26, 18, 10)
# Specialists use one cost and one credit unit. Each side is capped at 6.
EXPERTS = {
    "plain": ({}, {}),
    "relay": ({"dirty": 3, "second": 1}, {"handoff": 3, "third": 1.5}),
    "unroof": ({"locked": 2, "deep": 1}, {"peel": 2, "skim": 2, "shared": 1}),
    "reserve": ({"scarce": 2, "doubleI": 3}, {"tool": 2, "ready": 2}),
    "square": ({"badO": 3, "noPad": 1}, {"park": 2, "vacancy": 1.5}),
    "flush": ({"mass": 1, "split": 1.5}, {"double": 3, "skim": 2}),
    "rush": ({"closed": 3, "delay": 1}, {"ready": 2, "choice": 0.7}),
    "access": ({"cliff": 1, "tunnel": 2}, {"width": 1, "flat": 0.75}),
    "vacate": ({"crust": 2, "remote": 1}, {"light": 2.5, "third": 1.5}),
    "diversity": ({"scarce": 1.5, "edge": 2}, {"options": 1, "spare": 1}),
    "compress": ({"height": 1, "void": 2}, {"shared": 1, "double": 2}),
    "floor": ({"overhang": 1, "split": 2}, {"peel": 2, "flat": 1}),
    "double": ({"pinch": 2, "second": 1}, {"double": 2, "release": 3}),
    "ladder": ({"trap": 2.5, "edge": 1}, {"third": 3, "open2": 1.5}),
    "buffer": ({"badO": 2, "dirty": 2}, {"park": 3, "bail": 2}),
    "recycle": ({"locked": 1, "remote": 1.5}, {"release": 3, "vacancy": 2}),
}
MENUS = (
    ("plain", "rush", "unroof", "relay"),
    ("reserve", "square", "access", "flush"),
    ("vacate", "diversity", "compress", "floor"),
    ("double", "ladder", "buffer", "recycle"),
)
BASES = ("debt", "surface", "supply", "tempo")


def make(base, plan):
    assert base in BASES and len(plan) <= len(CUTS) + 1
    rows = [[0.0] * n for n in (90, 90, 1, 374, 90, *([64] * 465), *([32] * 65), 1, 32)]
    _mean, inv, _intercept, sparse, linear = rows[:5]
    b1, b2, v = rows[5], rows[470], rows[536]
    inv[:] = [1 / 16] * 90
    inv[0] = 1 / 64
    for j in (20, 21, 22, 45, 46, 48):
        inv[j] = 1 / 256
    # First-order future work. Count unfilled cells of the union of the
    # roofs once, then charge for access to the first hole and buried voids.
    d = {
        0: 1.61,
        7: 0.009,
        21: 0.012,
        22: 0.18,
        23: 0.32,
        25: 0.20,
        28: 0.21,
        36: 0.105,
        42: 0.105,
        44: 0.052,
        45: 0.055,
        46: 0.064,
        47: 0.026,
        49: 0.055,
        52: 0.19,
        54: -0.04,
        58: -0.25,
        64: 0.08,
        68: 0.53,
        72: 0.115,
        73: 0.065,
        82: -0.046,
        83: -0.18,
        84: -0.24,
    }
    s = {
        166: -0.32,
        167: 0.20,
        171: -0.09,
        172: -0.09,
        183: -0.23,
        184: -0.16,
        289: -0.1,
        336: 0.20,
    }
    if base == "surface":
        d.update(
            {
                3: 0.025,
                7: 0.003,
                18: 0.052,
                20: 0.005,
                47: 0.012,
                49: 0.09,
                56: -0.08,
                57: -0.06,
                61: -0.09,
                63: 0.073,
                80: 0.09,
                86: -0.17,
            }
        )
    elif base == "supply":
        d.update(
            {
                28: 0.07,
                33: -0.055,
                34: -0.17,
                35: -0.25,
                41: -0.065,
                51: 0.11,
                54: -0.13,
                66: 0.21,
                69: 0.28,
                82: -0.02,
                87: 0.14,
            }
        )
        s.update({166: -0.48, 167: 0.32, 173: -0.12, 335: 0.14, 337: 0.26})
    elif base == "tempo":
        d.update(
            {
                0: 1.8,
                4: -0.04,
                30: 0.066,
                37: 0.04,
                43: 0.035,
                45: 0.036,
                46: 0.021,
                59: -0.15,
                60: -0.08,
                70: 0.12,
                71: -0.15,
                83: -0.33,
            }
        )
        s.update({183: -0.43, 184: -0.32, 289: -0.21})
    for j, x in d.items():
        linear[j] = x / inv[j]
    for j, x in s.items():
        sparse[j] = x
    names = {}

    def sense(name, bias=0, bits=None, dense=None):
        i = len(names)
        assert name not in names and i < 64
        names[name] = i
        b1[i] = bias
        for j, x in (bits or {}).items():
            rows[6 + j][i] = x
        for j, x in (dense or {}).items():
            rows[380 + j][i] = x / inv[j]

    sense("closed", 1, {183: -1})
    sense("second", 1, {184: -1})
    sense("open2", 0, {185: 1})
    sense("third", -1, {185: 1, 289: 1})
    sense("dirty", 0, {334: 1})
    sense("handoff", 0, {333: 1})
    sense("ready", dense={83: 1})
    sense("options", dense={82: 1})
    sense("choice", dense={41: 1})
    sense("delay", 0, {309: 1}, {35: -1})
    sense("pinch", 0, {330: 1, 331: 1, 333: -1})
    sense("edge", -1, {160: 1, 309: 1})
    sense("trap", -1, {304: 1, 334: 1, 330: 1})
    # How many cells can be serviced by the very same skim?
    sense("shared", dense={30: 0.25, 37: 0.25, 46: -0.25})
    sense("deep", -1, dense={45: 0.25})
    sense("remote", -1, dense={46: 0.25, 45: -0.25})
    sense("peel", 0, {300: 1, 303: 1})
    sense("skim", 0, {361: 1})
    sense("locked", 0, {306: 1, 307: 1})
    sense("release", -1, {297: 1}, {60: 1})
    sense("double", dense={58: 1, 59: 0.5})
    sense("vacancy", 0, {301: 1}, {86: 1})
    sense("scarce", 0, {336: 1, 337: 1}, {68: 1})
    sense("doubleI", -1, dense={32: 1, 40: 1, 52: 1})
    sense("tool", 0, {310: 1})
    sense("spare", 0, {166: 1, 173: 1}, {52: -1, 32: -1})
    sense("tunnel", 0, {330: 1, 166: -1, 173: -1})
    sense("park", 0, {312: 1})
    sense("badO", 0, {311: 1})
    sense("noPad", 1, dense={54: -1})
    sense("bail", -1, {167: 1, 303: 1, 300: 1})
    sense("light", 0, {366: 1})
    sense("mass", -2, dense={3: 0.125})
    sense("height", -4, dense={18: 1})
    sense("void", dense={23: 1})
    sense("overhang", dense={64: 1})
    sense("split", -2, dense={49: 0.25})
    sense("crust", -1, dense={72: 1, 73: 1})
    sense("cliff", -1, dense={65: 1})
    sense("width", -3, dense={89: 1})
    sense("flat", dense={54: 1})
    sense("debt", dense={46: 0.25})
    sense("risk", dense={87: 1})
    # g_k is 6 above the split and exactly 0 below or on it.
    for k, n in enumerate(CUTS):
        sense(k, -6 * n, dense={0: 6})

    def combine(j, cost, terms, bias=0):
        b2[j] = bias
        v[j] = cost
        for name, x in terms.items():
            rows[471 + names[name]][j] = x

    # Common terms model unavoidable repair, safe access, and resource conflicts.
    combine(0, 0.27, {"debt": 1, "skim": -1, "double": -1, "shared": -0.25})
    combine(1, 0.24, {"closed": 2, "locked": 1, "peel": -2, "bail": -1})
    combine(2, -0.31, {"open2": 1, "handoff": 1, "third": 1, "risk": -0.35}, -1)
    combine(3, 0.21, {"doubleI": 1, "tool": -1, "spare": -1, "scarce": 1})
    combine(4, 0.24, {"badO": 1.5, "void": 1, "overhang": 0.5, "skim": -0.5})
    combine(5, -0.23, {"options": 0.32, "choice": 0.18, "delay": -1, "dirty": -1})
    combine(6, -0.26, {"release": 1, "double": 1, "ready": 1}, -1)
    combine(7, 0.15, {"remote": 0.65, "deep": 0.5, "split": 0.35, "light": -1})
    for k, expert in enumerate(plan):
        for sign, terms in enumerate(EXPERTS[expert]):
            if not terms:
                continue
            # Each inhibitor exceeds the largest possible unmasked sum.
            weights = dict(terms)
            bias = 0
            if k:
                weights[k - 1] = -10
            if k < len(CUTS):
                weights[k] = 10
                bias = -60
            combine(8 + 2 * k + sign, (-1 if sign else 1) * 0.31, weights, bias)
    return (
        "SPATIAL_VAL_V5 374 90 64 32\n"
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in rows)
    ).encode()

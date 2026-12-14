"""Generate the 15 local variants in a separate output directory."""

import sys
from pathlib import Path

import numpy as np
from brain import parent_weights

root = Path(sys.argv[1])
lines = parent_weights().decode().splitlines()
x = np.array([list(map(float, l.split())) for l in lines[6:471]])
y = np.array([list(map(float, l.split())) for l in lines[471:536]])
v = np.fromstring(lines[537], sep=" ")


def save(name, X, Y):
    assert X.shape == (465, 64) and Y.shape == (65, 32)
    assert np.isfinite(X).all() and np.isfinite(Y).all()
    out = root / name / "models"
    out.mkdir(exist_ok=True, parents=True)
    r = lines[:]
    for i, a in enumerate([*X, *Y], 6):
        r[i] = " ".join(f"{k:.7f}" for k in a)
    (out / "spatial_bc4.txt").write_text("\n".join(r) + "\n")


def amplify(name, ids, g, h):
    X = x.copy()
    Y = y.copy()
    X[ids] *= g
    Y[1:] += h * (Y[1:] @ v)[:, None] * v / (v @ v)
    save(name, X, Y)


amplify(
    "relief",
    [*range(121, 161), *range(250, 282), *range(331, 336), *range(375 + 82, 375 + 88)],
    1.55,
    0.14,
)
amplify(
    "access",
    [*range(282, 311), *range(375 + 28, 375 + 47), 375 + 70, 375 + 72, 375 + 73],
    1.35,
    0.12,
)
amplify(
    "supply",
    [
        *range(167, 181),
        *range(309, 314),
        334,
        335,
        336,
        337,
        338,
        375 + 34,
        375 + 35,
        375 + 68,
        375 + 69,
        375 + 83,
        375 + 84,
    ],
    1.65,
    -0.1,
)
X = x.copy()
Y = y.copy()
Y[1:] = np.where(Y[1:] * v > 0, Y[1:] * 1.15, Y[1:] * 1.04)
X[1:81] *= 0.70
X[121:161] *= 1.45
save("local", X, Y)

# Every gate is an AND of required bits and absent vetoes on the legal board.
# Route each binary result into a second-layer ReLU, with the output vector fixed.
slots = [23, 48, 56, 55, 8, 17, 42, 13]


def circuit(name, features, strength=1.0):
    X = x.copy()
    Y = y.copy()
    for unit, (need, avoid, delta) in zip(slots, features, strict=True):
        X[:, unit] = 0
        Y[1 + unit] = 0
        X[0, unit] = 1 - len(need)
        for bit in need:
            X[1 + bit, unit] = 1
        for bit in avoid:
            X[1 + bit, unit] = -1
        # Predicted cost falls when the negative output channel 14 fires.
        channel = 14 if delta < 0 else 4
        Y[1 + unit, channel] = strength * delta / v[channel]
    save(name, X, Y)


runway = [
    ([333, 289], [], -0.24),  # clean Hold and open third hole
    ([332, 289], [334], -0.13),
    ([185, 289, 293], [], -0.10),
    ([330], [333], 0.18),
    ([298], [361], 0.13),
    ([334], [361], 0.12),
    ([303, 285], [], -0.15),
    ([307], [300, 301], 0.17),
]
circuit("runway", runway)
circuit("rush", runway, 2.4)
circuit(
    "bridge",
    [
        ([300, 285], [], -0.24),
        ([303, 285], [], -0.19),
        ([301, 312], [], -0.17),
        ([297, 361], [], -0.22),
        ([298], [361], 0.20),
        ([306], [361], 0.21),
        ([307, 365], [], 0.22),
        ([311], [185], 0.28),
    ],
)
circuit(
    "reserve",
    [
        ([330], [166, 173], 0.30),
        ([330, 166], [], -0.21),
        ([335, 285], [166, 173], 0.16),
        ([312, 303], [], -0.32),
        ([311], [], 0.26),
        ([313, 289], [], -0.10),
        ([333, 305], [], -0.18),
        ([334], [173], 0.11),
    ],
)

# Combine clipped dense features with indicators for clean access.
mean, inv = [np.fromstring(s, sep=" ") for s in lines[1:3]]


def conjunction(X, Y, unit, bias, raw, bits):
    X[:, unit] = 0
    Y[1 + unit] = 0
    X[0, unit] = bias
    for j, k in raw.items():
        X[375 + j, unit] = k / inv[j]
        X[0, unit] += mean[j] * k
    for j, k in bits.items():
        X[1 + j, unit] = k


def deep(name, bonus, tax):
    X = x.copy()
    Y = y.copy()
    # Four tests require both a viable dig and a route onward.
    conjunction(X, Y, 23, 0, {44: -1}, {289: 1})
    conjunction(X, Y, 48, 0, {43: -1}, {333: 1})
    conjunction(X, Y, 56, -1, {}, {332: 1, 293: 1, 334: -1})
    conjunction(X, Y, 55, -1, {}, {305: 1, 327: 1})
    # Near-full rows that may be removed in one preparation move.
    conjunction(X, Y, 8, -1, {}, {300: 1, 303: 1, 285: 1})
    conjunction(X, Y, 17, -1, {}, {301: 1, 312: 1})
    conjunction(X, Y, 42, -1, {}, {307: 1, 365: 1})
    conjunction(X, Y, 13, -1, {}, {330: 1, 309: 1, 173: -1})
    Y[:, 2] = 0
    Y[0, 2] = -2 * bonus
    for j in [23, 48, 56, 55]:
        Y[1 + j, 2] = 2 * bonus
    Y[1 + 8, 14] = 0.95 * bonus
    Y[1 + 17, 14] = 0.90 * bonus
    Y[1 + 42, 4] = 1.55 * tax
    Y[1 + 13, 19] = 1.70 * tax
    save(name, X, Y)


deep("crest", 1.6, 1.2)
deep("surge", 0.56, 0.55)
# Redistribute activation between dominant competing H1 units while
# keeping their existing connection signs.
for name, g in [("push", 0.33), ("pull", -0.40)]:
    X = x.copy()
    Y = y.copy()
    for i in [22, 36, 43]:
        X[375 + 42 : 375 + 47, i] *= 1 + g
        Y[1 + i, [4, 14, 19, 22, 25, 29]] *= 1 + g
    save(name, X, Y)

units = [22, 36, 43, 60]
edges = [4, 14, 19, 22, 25, 29]
X = x.copy()
Y = y.copy()
X[0, units] -= 0.072
Y[np.ix_(np.array(units) + 1, edges)] *= 1.52
save("threshold", X, y)
save("links", x, Y)
# Amplify first layer selectivity instead of just shifting the threshold.
X[1:, units] *= 1.22
save("coupled", X, Y)

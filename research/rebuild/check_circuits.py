"""Test the serialized ReLU6 circuits, independently of game scores. Requires NumPy."""

import itertools

import balance
import circuit
import closing
import compact
import matching
import numpy as np
import packing
import pressure


def load(blob):
    header, *lines = blob.decode().splitlines()
    version, sd, dd, h1, h2 = header.split()
    assert (version, sd, dd) == ("SPATIAL_VAL_V5", "374", "90")
    h1, h2 = int(h1), int(h2)
    assert 0 < h1 <= 64 and 0 < h2 <= 32
    a = [np.fromstring(row, dtype=np.float32, sep=" ") for row in lines]
    assert list(map(len, a)) == [90, 90, 1, 374, 90] + [h1] * 465 + [h2] * (1 + h1) + [
        1,
        h2,
    ]
    assert all(np.isfinite(r).all() for r in a)
    return a


def check_intervals(module):
    # Evaluate the 101 row counts as in prepare_fast, including f32 folding.
    # For each H2 unit bound *all* non-gate neurons independently by [0,6].
    cuts = module.CUTS
    groups = len(cuts) + 1
    signed = module is balance
    first = 45 if signed else 43
    size = 1 if signed else 2
    out = len(balance.READ) if signed else 8
    r = np.arange(101, dtype=np.float32)[:, None]
    active = (r <= np.array(cuts)).sum(axis=1)
    for base, menu in itertools.product(module.BASES, module.MENUS):
        for offset in range(4):
            plan = [menu[(i + offset) % 4] for i in range(groups)]
            a = load(module.make(base, plan))
            gates = slice(first, first + len(cuts))
            w = a[380][gates] * a[1][0]
            bias = a[5][gates] - a[0][0] * w
            assert not any(
                np.any(row[gates]) for j, row in enumerate(a[6:470], 6) if j != 380
            )
            h = np.clip(bias + r * w, 0, 6)
            assert np.array_equal(h, (r > np.array(cuts)) * 6)
            u = np.stack(a[471:535])
            const = h @ u[gates] + a[470]
            u[gates] = 0
            upper = const + np.maximum(u, 0).sum(axis=0) * 6
            for k, name in enumerate(plan):
                for j in range(out + k * size, out + (k + 1) * size):
                    assert (upper[active != k, j] <= 0).all()
                    assert (const[active == k, j] == (3 if signed else 0)).all()
    print("Checked 0..100 remaining rows and all expert menus:", module.__name__)


def assignments():
    # Multiplicity is hand plus a mask bit. Two copies satisfy distinct demands.
    # This tests the local assignment only, not full SRS reachability.
    shapes = matching.SHAPES
    cases = np.array(
        list(itertools.product(range(16), range(16), range(64), range(7))), dtype=int
    )
    l1, r1 = divmod(cases[:, 0], 4)
    l2, r2 = divmod(cases[:, 1], 4)

    def masks(l, r):
        return np.stack(
            [l >= 0, (l == 0) | (r == 0), l == 0, r == 0, r <= 1, l <= 1], axis=1
        )

    hand = cases[:, 3, None] == np.asarray(shapes)
    visible = (cases[:, 2, None] >> np.arange(6)) & 1
    stock = visible + hand
    a = load(matching.make("hall"))
    cols = matching.SLOTS
    W = np.stack(a[6:380])[:, cols]
    U = np.stack(a[471:535])[cols][:, matching.OUTPUTS[:8]]
    actual = a[5][cols] + W[249 + cases[:, 0]] + W[265 + cases[:, 1]] + W[183] + W[185]
    actual += W[166 + cases[:, 3]] + visible @ W[173 + np.array(shapes)]
    tests = np.clip(np.clip(actual, 0, 6) @ U + a[470][matching.OUTPUTS[:8]], 0, 6)
    A = masks(l1, r1) * stock
    B = masks(l2, r2) * stock
    a_count = A.sum(axis=1)
    b_count = B.sum(axis=1)
    assert np.array_equal(tests[:, 0], a_count == 0)
    assert np.array_equal(tests[:, 1], b_count == 0)
    conflict = (a_count == 1) & (b_count == 1) & ((A * B).sum(axis=1) == 1)
    assert np.array_equal(tests[:, 2:].sum(axis=1), conflict)
    print("Checked two-hole supply assignments:", len(cases))


def bound(a):
    low = a[-2][0]
    for v in a[-1]:
        if v < 0:
            low += np.float32(6) * v
    return int(np.floor(low / (1 + abs(low) / 5) * 100)) - 2


def vetoes():
    parent = load(balance.brain.make(balance.brain.parent_weights(), "contours", 0.8))
    r = np.arange(101, dtype=np.float32)[:, None]
    for module in (pressure, packing, closing):
        if module is closing:
            cases = [
                (b, [rule]) for b in ["approach", "close"] for rule in closing.RULES
            ]
        else:
            cases = [
                (b, [rule] * len(module.CUTS))
                for b in module.BASES
                for m in module.MENUS
                for rule in m
            ]
        for base, plan in cases:
            a = load(module.make(base, plan))
            assert bound(a) == bound(parent) == -269
            cuts = [12 if base == "close" else 22] if module is closing else module.CUTS
            count = 3 if module is closing else len(cuts)
            gates = list(pressure.INPUTS[: len(cuts)])
            w = a[380][gates] * a[1][0]
            assert all(
                not row[gates].any() for j, row in enumerate(a[6:470], 6) if j != 380
            )
            h = np.clip(a[5][gates] - a[0][0] * w + r * w, 0, 6)
            assert np.array_equal(h, (r > np.array(cuts)) * 6)
            u = np.stack(a[471:535])
            const = h @ u[gates] + a[470]
            u[gates] = 0
            upper = const + np.maximum(u, 0).sum(axis=0) * 6
            for k, j in enumerate(pressure.SINKS[:count]):
                off = (
                    (r[:, 0] > cuts[0])
                    if module is closing
                    else ((r <= np.array(cuts)).sum(axis=1) != k + 1)
                )
                assert (upper[off, j] <= 0).all(), (module, base, plan, k)
        print("Verified inactive intervals and output bound:", module.__name__)


def raw_output(a, bits, dense):
    w = np.stack(a[5:470])
    z = np.clip((dense - a[0]) * a[1], -3, 3)
    h = np.clip(w[0] + bits @ w[1:375] + z @ w[375:], 0, 6)
    u = np.clip(a[470] + h @ np.stack(a[471:-2]), 0, 6)
    return a[-2][0] + u @ a[-1]


def check_compact():
    # Random input combinations stress the algebra of the merge. They
    # are not game states or evidence of play strength.
    rng = np.random.default_rng(301)
    r = np.repeat(np.arange(101), 32)
    bits = rng.integers(0, 2, (len(r), 374)).astype(np.float32)
    dense = rng.uniform(0, 12, (len(r), 90)).astype(np.float32)
    dense[:, 0] = r
    for base, rule in (("blocking", "supply"), ("scarcity", "danger")):
        a = load(pressure.make(base, ["baseline"] * 8 + [rule, rule]))
        b = load(compact.make("merge", [base, rule]))
        assert bound(a) == bound(b) == -269
        np.testing.assert_allclose(
            raw_output(a, bits, dense), raw_output(b, bits, dense), atol=2e-5, rtol=1e-5
        )
        c = load(compact.make("ablate", [base, rule]))
        assert bound(c) == -269
    print("Verified the interval merge over both designs:", 2 * len(r))


if __name__ == "__main__":
    check_intervals(circuit)
    check_intervals(balance)
    assignments()
    vetoes()
    check_compact()

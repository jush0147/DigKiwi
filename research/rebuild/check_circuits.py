"""Test the serialized ReLU6 circuits, independently of game scores. Requires NumPy."""

import itertools

import numpy as np

import balance
import circuit
import matching


def load(blob):
    header, *lines = blob.decode().splitlines()
    assert header == "SPATIAL_VAL_V5 374 90 64 32"
    a = [np.fromstring(row, dtype=np.float32, sep=" ") for row in lines]
    assert list(map(len, a)) == [90, 90, 1, 374, 90] + [64] * 465 + [32] * 65 + [1, 32]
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
        plan = [menu[i % 4] for i in range(groups)]
        for offset in range(4):
            plan = (
                plan[1:] + plan[:1]
                if groups % 4 == 0
                else [menu[(i + offset) % 4] for i in range(groups)]
            )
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


if __name__ == "__main__":
    check_intervals(circuit)
    check_intervals(balance)
    assignments()

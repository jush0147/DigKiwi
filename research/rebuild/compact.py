"""Shrink the actual V5 dimensions after merging two consecutive cost bands."""

import pressure
from balance import READ

BASES = ("merge", "ablate")


def make(base, plan):
    assert base in BASES
    source, rule = plan
    assert (source, rule) in (("blocking", "supply"), ("scarcity", "danger"))
    raw = pressure.make(source, ["baseline"] * 8 + [rule, rule])
    a = [list(map(float, line.split())) for line in raw.decode().splitlines()[1:]]
    # The 9..14 and 1..8 intervals have identical rules and readouts. Use
    # just the final unit, inhibiting it at r>14 instead of r>8.
    out = pressure.SINKS[-1]
    a[471 + pressure.INPUTS[9]][out] = 0
    a[471 + pressure.INPUTS[8]][out] = -16
    # All other interval circuits output zero. Unit 31 has zero incoming
    # weights, but its negative coefficient is part of the pruning bound.
    keep2 = [j for j in range(32) if j not in pressure.SINKS[:-1]]
    if base == "ablate":
        # Also drop the second-layer units dormant on the independent J1
        # probe. This is an approximate ablation, unlike the interval merge.
        for j in keep2:
            if j not in (*READ, out, 31):
                a[536][31] += min(a[536][j], 0)
        keep2 = sorted([*READ, out, 31])
    keep1 = [i for i in range(64) if any(a[471 + i][j] for j in keep2)]
    rows = a[:5] + [[row[i] for i in keep1] for row in a[5:470]]
    rows.extend([[a[r][j] for j in keep2] for r in (470, *(471 + i for i in keep1))])
    rows.extend([a[535], [a[536][j] for j in keep2]])
    header = f"SPATIAL_VAL_V5 374 90 {len(keep1)} {len(keep2)}\n"
    return (
        header
        + "".join(" ".join(format(x, ".10g") for x in row) + "\n" for row in rows)
    ).encode()

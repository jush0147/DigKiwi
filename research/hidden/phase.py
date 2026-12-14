"""Switch a conditional bonus on as the visible count of remaining rows falls."""

from brain import GATES, PARENT, SLOTS, sha256

CUTS = (80, 60, 40, 25)
# Additional alternatives for a continuing race.
TESTS = {
    **GATES,
    "relax": [([185], [], 0), ([289], [], 0), ([332], [], 0), ([327], [], 0)],
    "recovery": [([300], [], 0), ([303], [], 0), ([285], [], 0), ([361], [], 0)],
    "wide": [([333], [], 0), ([289], [], 0), ([332], [], 0), ([293], [], 0)],
    "lean": [([366], [], 0), ([327], [], 0), ([305], [], 0), ([333], [], 0)],
}


def make(parent, family, cutoff):
    assert sha256(parent).hexdigest() == PARENT and cutoff in CUTS
    lines = parent.decode().splitlines()
    mean = float(lines[1].split()[0])
    inv = float(lines[2].split()[0])
    w = [list(map(float, s.split())) for s in lines[6:471]]
    u = [list(map(float, s.split())) for s in lines[471:536]]
    # Low-impact H1 units found on the independent J1 probe.
    for i in SLOTS:
        for row in w:
            row[i] = 0.0
        u[1 + i] = [0.0] * 32
    # At r <= cutoff this neuron contributes zero inhibition. At r >=
    # cutoff + 1 it blocks the three new H2 responses, even at maximum input.
    blocker = SLOTS[-1]
    w[0][blocker] = mean - cutoff
    w[375][blocker] = 1 / inv
    rules = TESTS[family]
    for i, (need, avoid, _) in zip(SLOTS, rules):
        w[0][i] = 1 - len(need)
        for k in need:
            w[k + 1][i] = 1.0
        for k in avoid:
            w[k + 1][i] = -1.0
    for j in (2, 6, 13):
        for row in u:
            row[j] = 0.0
        u[1 + blocker][j] = -32.0
    if family in GATES:
        # A carry bonus for two or more compatible conditions, vetoed
        # by the family-specific risk bits. H2:2,6,13 have negative readouts.
        u[0][2] = -0.5
        for i, (_, _, delta) in zip(SLOTS, rules):
            u[1 + i][2] = -14 * delta
            if delta < 0:
                u[1 + i][6] = 3
            else:
                u[1 + i][6] = -4
        u[0][6] = -3.0
        u[1 + SLOTS[0]][13] = 4.0
        u[1 + SLOTS[1]][13] = 4.0
        u[0][13] = -4.0
    else:
        # Majority test plus two conjunctions.
        for i in SLOTS[:4]:
            u[i + 1][2] = 2.0
        u[0][2] = -3.0
        for j, pair in [(6, (0, 2)), (13, (1, 3))]:
            for n in pair:
                u[1 + SLOTS[n]][j] = 5.0
            u[0][j] = -5.0
    for n, row in enumerate(w + u, 6):
        lines[n] = " ".join(f"{a:.7f}" for a in row)
    return ("\n".join(lines) + "\n").encode()

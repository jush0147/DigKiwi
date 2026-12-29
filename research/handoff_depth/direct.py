"""Re-search the lower bounds with actual Stacker moves. No shape BFS used."""

import json
import subprocess
from source import PIECES, rows, run

# Decimal PXY for DD, PX for ZD, P indexes IJLOSTZ.
EXAMPLES = [
    (4731, "DD", [218, 248, 184, 80, 40, 15]),
    (4551, "DD", [183, 141, 113, 148, 181]),
    (4510, "DD", [185, 184, 180]),
    (2519, "ZD", [15, 12, 13]),
    (264, "DD", [258, 194, 92, 52]),
    (
        4603,
        "DD",
        [
            100 * p + 10 * x + y
            for p in range(7)
            for x in range(10)
            for y in range(10)
            if x != 8 and y != x
        ],
    ),
]


def trial():
    raw = rows()

    def lines(file):
        with open("target/" + file) as f:
            return list(map(json.loads, f))

    states = lines("states")
    cases = lines("cases")
    table = lines("table")
    tests = []
    for j, goal, codes in EXAMPLES:
        a, r = raw[j]
        assert len(a["keys"]) == 9
        for code in codes:
            if goal == "DD":
                p, x, y = code // 100, code // 10 % 10, code % 10
            else:
                p, x = divmod(code, 10)
                y = (x + 1) % 10
            assert x != cases[j]["q"] and x != y
            for idx, state in enumerate(cases[j]["ids"]):
                job = [states[state], PIECES[p], x, y, goal]
                t = table[state]
                ok = t["dd"][p][x] >> y & 1 if goal == "DD" else t["z"][p] >> x & 1
                tests.append((j, idx, goal, code, job, ok))
    proc = subprocess.run(
        ["target/release/direct"],
        input="".join(json.dumps(t[4]) + "\n" for t in tests),
        text=True,
        capture_output=True,
        check=True,
    )
    replay = []
    records = []
    for (j, idx, goal, code, job, ok), v in zip(
        tests, map(json.loads, proc.stdout.splitlines()), strict=True
    ):
        assert bool(v) == bool(ok), (j, idx, code, v, ok)
        a, r = raw[j]
        (_, p, x, y, _) = job
        tail = r[-1][idx][1]
        records.append((j, idx, goal, code, tail, v))
        if not v:
            continue
        assert len(v) == 2 and all(len(k) <= 40 for k in v)
        pieces = a["pieces"][:10] + p + PIECES.replace(p, "") + PIECES
        holes = a["garbage"][:7] + str(x) + str(y)
        while len(holes) < 100:
            holes += str((int(holes[-1]) + 1) % 10)
        replay.append(
            dict(
                a,
                tag=f"{j}.{idx}.{goal}.{code}",
                keys=a["keys"][:-2] + tail + v,
                garbage=holes,
                pieces=pieces,
            )
        )
    trace = run(replay)
    for a in replay:
        t = trace[a["tag"]]
        j, idx, goal, code = a["tag"].split(".")
        end = t[-3]
        assert (
            end[0] == 7
            and [end[2], end[1], *end[3:5]] == states[cases[int(j)]["ids"][int(idx)]]
        )
        assert t[-1][0] == 7 + goal.count("D")
        assert t[-2][8] == 1
        if goal == "ZD":
            assert t[-3][7] == 0 and t[-2][1] == 9
        else:
            assert t[-3][8] == 1
    print("direct", len(tests), "replay", len(replay))
    for row in records:
        print(json.dumps(row, separators=(",", ":")))


if __name__ == "__main__":
    trial()

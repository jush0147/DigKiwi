"""Extract on-policy button strings. Replay from the public midgame with native Stacker."""

import json
import sys
from collections import Counter

from direct import win
from frontier import pair, which
from worlds import U, W, allw, details

sys.path.insert(0, "../third_handoff")
from commands import advance, moves, run
from study import static


def end(seq, state, n, returns):
    h, g, b, t, holes = state
    assert 1 <= n <= 3 and len(holes) == 1
    for p0 in sorted({h, seq[t]}):
        if n == 1 and not static(list(b), int(holes[0]), p0):
            continue
        for d, v in moves(b, g, p0, holes[0]):
            if d != (n == 1):
                continue
            keys, nextstate = advance(seq, state, p0, d, v)
            if d:
                return [keys]
            r = returns + int(nextstate[1] > g)
            if r > 1:
                continue
            tail = end(seq, nextstate, n - 1, r)
            if tail:
                return [keys] + tail


def witness(e, j, k, tag):
    w, s, t = allw[j]
    seq = "SJILTI" + w
    holes = "4872" + str(s) + str(t)
    long = (win[k][e] >> j) & 1
    assert win[3][e] >> j & 1
    options = []
    for i, (a, m, path, ww, r) in enumerate(details):
        if a != e or not (m >> s & 1):
            continue
        z = ww[W.index(w)]
        if long and not z[k if r else 0] >> t & 1:
            continue
        # Prefer a direct dig, then any finish without a second positive refill.
        options.append((long and not z[2] >> t & 1, long and r and not z[1] >> t & 1, len(path), i))
    _, need2, _, i = min(options)
    a, m, path, ww, r = details[i]
    state = "L", 3, (513,), 0, holes
    keys = []
    for piece, d, b, g, h in path:
        z, state = advance(seq, state, piece, d, b)
        assert state[:2] == (h, g)
        keys.append(z)
    if long:
        for n in range(1, 9 - len(path)):
            tail = end(seq, state, n, r - int(need2))
            if tail:
                break
        assert tail
        keys += tail
    assert max(map(len, keys)) <= 40
    seq += "".join(c for c in U if c not in w) + "IJLOSTZ" * 2
    while len(holes) < 100:
        holes += str((int(holes[-1]) + 1) % 10)
    case = dict(
        tag=f"{tag}.{w}.{s}{t}.{e}",
        keys=keys,
        pieces=seq,
        start=[[513] + [0] * 8, 3, 0, "L"],
        garbage=holes,
    )
    return case, (path, 5 + long, bool(need2))


def main():
    rows = []
    for j, q in enumerate(allw):
        for tag, e, k in [("A", 124, 0), ("B", which(q), 1)]:
            if win[3][e] >> j & 1:
                rows.append(witness(e, j, k, tag))
    for q, single in zip(pair, [428, 124]):
        j = allw.index(q)
        assert win[1][single] >> j & 1 and win[0][128] >> j & 1
        rows.append(witness(128, j, 0, "joint"))
        rows.append(witness(single, j, 1, "alone" + str(single)))
    for t in (3, 5, 7, 9):
        rows.append(witness(419, allw.index(("JO", 1, t)), 0, "five"))
    rows.append(witness(399, allw.index(("OZ", 9, 3)), 0, "five"))
    traces = run([a for a, _ in rows])
    ledger = {}
    counts = Counter()
    with open("target/keys", "w") as out:
        for case, (path, score, two) in rows:
            name = case["tag"]
            trace = traces[name]
            for i, (piece, d, b, g, h) in enumerate(path):
                assert trace[i][6] == piece and trace[i][8] == d
                assert trace[i + 1][1:4] == [g, list(b) + [0] * (15 - len(b)), h]
            assert trace[-1][0] == score
            tag = name.split(".")[0]
            # Ignore everything after T and V, even if extra signals would be visible.
            for i, (a, z) in enumerate(zip(trace, case["keys"])):
                obs = (
                    tag,
                    tuple(case["keys"][:i]),
                    case["pieces"][: min(8, i + 6)],
                    case["garbage"][: min(6, a[0] + a[1])],
                )
                assert ledger.setdefault(obs, z) == z
            heights = [r[1] for r in trace]
            assert two == (sum(x < y == 9 for x, y in zip(heights, heights[1:])) == 2)
            if tag == "joint" or two:
                print(name, case["keys"], heights)
            counts[tag, score, two] += 1
            print(json.dumps(case, separators=(",", ":")), file=out)
    print(
        "successful short paths including extensions",
        len(rows),
        "locks",
        sum(len(q["keys"]) for q, _ in rows),
    )
    print("native results", sorted(counts.items()), "distinct decisions", len(ledger))


if __name__ == "__main__":
    main()

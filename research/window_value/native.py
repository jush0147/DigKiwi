"""Recover and replay discarded handoffs and all price observations."""

import json
import itertools
import subprocess
import sys
from data import inventory, setup, PRE, WORDS, histories, first, menu


def compact():
    ix = {str(p): i for i, (e, s, p, _) in enumerate(histories())}
    with (
        open("target/requests-keys") as src,
        open("target/buttons") as keys,
        open("target/keys", "w") as out,
    ):
        for (path, seq, holes, t, n, g, h, b, extra), ks in zip(
            map(json.loads, src), map(json.loads, keys), strict=True
        ):
            assert not extra
            w = WORDS.index(seq[6:9]) * 1000 + int(holes[4:])
            assert (seq, holes) == setup(w)
            print(
                json.dumps(
                    [ix[str(path)], w, t, n, g, h, b, ks], separators=(",", ":")
                ),
                file=out,
            )


def cases():
    shelf = inventory(77)
    special = {}
    wanted = set()
    for w, j, k, z, cards in menu():
        for a, (n, g, h, b), m in cards:
            if a not in shelf:
                wanted.add((a, w, n, g, h, b))
    for w, j, holes, vs in map(json.loads, open("target/pairs")):
        for side, (a, (n, g, h, b), m) in enumerate(vs):
            special[a, w, n, g, h, tuple(b)] = (side, holes)
    prices = {}
    for line in open("target/requests"):
        salt, w, index, side, o = line.split("\t")
        prices[int(w), int(side), int(index)] = json.loads(o)
    assert len(prices) == 408
    paths = histories()
    ledger = {}
    count = 0
    ids = set()
    for a, w, t, n, g, h, b, keys in map(json.loads, open("target/keys")):
        code = a, w, n, g, h, tuple(b)
        ids.add(a)
        wanted.discard(code)
        for sample in range(6 if code in special else 1):
            word, holes = setup(w)
            o = None
            if code in special:
                side, holes = special[code]
                o = prices.pop((w, side, sample))
                assert n == 8
                preview = "".join(o["next"][1:])
                assert len(set(preview)) == 4
                word += preview + "".join(sorted(set("IJLOSTZ") - set(preview)))
                k, z = first(paths[a][2])
                assert (k, z) == (4, True)
                assert ledger.setdefault(w, keys[:4]) == keys[:4]
                count += 1
            while len(holes) < 100:
                holes += str((int(holes[-1]) + 1) % 10)
            assert all(i != j for i, j in zip(holes, holes[1:]))
            item = dict(
                tag=f"{w}.{a}.{sample}",
                keys=keys,
                pieces=word + "IJLOSTZ" * 2,
                garbage=holes,
                start=[[513] + [0] * 8, 3, 0, "L"],
            )
            yield item, t, n, g, h, b, o, paths[a][2]
    assert len(ids) == 91 and not prices and not wanted and count == 408


def audit():
    stream = cases()
    count = locks = priced = longest = 0
    while rows := list(itertools.islice(stream, 384)):
        inp = "".join(json.dumps(r[0]) + "\n" for r in rows)
        raw = subprocess.check_output(
            [PRE / "target/release/verify"], text=True, input=inp
        )
        for row, line in zip(rows, raw.splitlines(), strict=True):
            item, t, n, g, h, b, o, path = row
            tag, trace, end = json.loads(line)
            assert tag == item["tag"] and len(trace) == n
            assert trace[t - 1][0] == 5 and trace[t][0] == 6 and trace[n - 1][0] == 6
            assert len(path) < t < n <= 9 and trace[len(path)][0] == 5
            for k, (p, d, v, g0, h0) in enumerate(path):
                assert trace[k][6] == p and trace[k][8] == d
                assert trace[k + 1][1:4] == [g0, v + [0] * (15 - len(v)), h0]
            assert end[:4] == [7, g, b + [0] * (15 - len(b)), h]
            if o:
                assert trace[3][7] == 0 and trace[4][1] == 9
                assert (o["current"], o["next"], o["hold"]) == (end[4], end[5], h)
                garbage = [
                    1023 ^ (1 << int(c)) for c in item["garbage"][7 : 7 + g][::-1]
                ]
                assert o["rows"] == garbage + end[2][: 20 - g]
                assert (o["locked"], o["remaining"], o["garbage_rows"]) == (
                    73 + n,
                    53,
                    g,
                )
                priced += 1
            count += 1
            locks += n
            longest = max(longest, *map(len, item["keys"]))
    assert longest <= 40
    print("traces", count, "locks", locks, "priced", priced, "max keys", longest)


if __name__ == "__main__":
    if "compact" in sys.argv:
        compact()
    audit()

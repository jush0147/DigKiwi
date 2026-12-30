"""Regenerate only relevant S rows from published inputs, including X and T times."""

from data import histories, setup, first, PRE, legacy
import json
import lzma
import subprocess
from collections import defaultdict
from pathlib import Path
from data import inventory


def engine(name, source, result, *args):
    with open("target/" + source) as inp, open("target/" + result, "w") as out:
        subprocess.run(
            [PRE / "target" / "release" / name, *args],
            stdin=inp,
            stdout=out,
            check=True,
        )


def prep():
    hist = histories()
    old = legacy()
    pairs = set()
    with (
        lzma.open("../incremental_refill/evidence/warm.xz") as inp,
        open("target/data", "w") as data,
        open("target/warm", "w") as warm,
    ):
        for j, (line, r) in enumerate(zip(inp, hist, strict=True)):
            idx, e, s, masks = json.loads(line)
            assert (idx, e, s) == (j, r[0], r[1])
            p = r[2]
            k, _ = first(p)
            for w, (a, b, c) in enumerate(masks):
                m = int(a, 16) | int(b, 16) | int(c, 16)
                while m:
                    bit = m & -m
                    m ^= bit
                    code = w * 1000 + (s.bit_length() - 1) * 100 + bit.bit_length() - 1
                    ref = old[code]
                    if ref >= 0 and hist[ref][2][:k] == p[:k]:
                        pairs.add((j, code))
            if any(a == j for a, w in pairs):
                print(json.dumps(r, separators=(",", ":")), file=data)
                print(line.decode().strip(), file=warm)
    assert len(pairs) == 11356
    return pairs


def collect(pairs):
    cards = defaultdict(dict)
    jobs = set()
    with open("target/table") as f:
        for (a, items), r in zip(
            map(json.loads, f), map(json.loads, open("target/data")), strict=True
        ):
            s = r[1].bit_length() - 1
            for w, code, t, n, g, h, b in items:
                m = int(code, 16)
                while m:
                    bit = m & -m
                    m ^= bit
                    i = w * 1000 + s * 100 + bit.bit_length() - 1
                    if (a, i) not in pairs:
                        continue
                    x = (a, n, g, h, tuple(b))
                    cards[i].setdefault(x, t)
                    for letter in {h, setup(i)[0][n]}:
                        jobs.add((tuple(b), g, letter))
    with open("target/questions", "w") as f:
        for job in sorted(jobs):
            print(json.dumps(job, separators=(",", ":")), file=f)
    engine("next", "questions", "moves", "audit")
    hits = dict(zip(sorted(jobs), map(int, open("target/moves")), strict=True))
    ref = legacy()
    data = histories()
    chosen = inventory(77)
    complete = set()
    with open("target/rebuilt", "w") as out, open("target/requests-keys", "w") as keys:
        for w, routes in sorted(cards.items()):
            p = ref[w]
            seq, holes = setup(w)
            k, z = first(data[p][2])
            values = []
            for (a, n, g, h, b), t in sorted(routes.items()):
                m = (hits[b, g, h] | hits[b, g, seq[n]]) & ~(1 << (w % 10))
                values.append([a, n, g, h, b, m])
                complete.add((a, w))
                if a not in chosen or (k == 4 and n == 8 and g == 5) or a not in seen:
                    record = (data[a][2], seq, holes, t, n, g, h, b, False)
                    print(json.dumps(record, separators=(",", ":")), file=keys)
                    seen.add(a)
            print(
                json.dumps([w, int(p), k, z, values], separators=(",", ":")), file=out
            )
    assert pairs == complete
    print("rebuilt", len(cards), len(jobs), len(complete), len(seen))


if __name__ == "__main__":
    seen = set()
    pairs = prep()
    engine("terminal-price", "data", "table", "cold")
    collect(pairs)
    assert Path("target/rebuilt").read_bytes() == Path("target/menu").read_bytes()
    engine("restore", "requests-keys", "buttons")

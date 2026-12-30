"""Fixed matched panel on an existing conditional table. No hidden preview in the menu."""

from data import menu, inventory, setup
from random import Random
import json
import sys
from concurrent.futures import ThreadPoolExecutor
import subprocess
from pathlib import Path


def pairs():
    shelf = inventory(77)
    for w, j, k, z, values in menu():
        if not z or k != 4:
            continue
        low = [(a, v, m) for a, v, m in values if v[:2] == (8, 5) and len(v[-1]) <= 6]
        kept = {v for a, v, m in low if a in shelf}
        lost = {v for a, v, m in low if a not in shelf} - kept
        if len(kept) != 1 or len(lost) != 1:
            continue
        x, y = next(iter(kept)), next(iter(lost))
        yield (
            w,
            j,
            [
                min(
                    (a, v, m)
                    for a, v, m in low
                    if v == q and ((a in shelf) == (q == x))
                )
                for q in [x, y]
            ],
        )


def generate():
    cases = list(pairs())
    assert len(cases) == 34
    with open("target/requests", "w") as out, open("target/pairs", "w") as meta:
        for w, j, pair in cases:
            rng = Random(76310000 + w)
            tape, holes = setup(w)
            for _ in range(5):
                holes += rng.choice("0123456789".replace(holes[-1], ""))
            print(json.dumps([w, j, holes, pair], separators=(",", ":")), file=meta)
            for sample in range(6):
                bag = rng.sample("IJLOSTZ", 7)
                seq = tape + "".join(bag)
                for branch, (a, (n, g, h, b), m) in enumerate(pair):
                    rows = (
                        [1023 ^ (1 << int(c)) for c in holes[7:][::-1]]
                        + list(b)
                        + [0] * (20 - g - len(b))
                    )
                    o = dict(
                        current=seq[n],
                        hold=h,
                        next=list(seq[n + 1 : n + 6]),
                        locked=73 + n,
                        remaining=53,
                        garbage_rows=g,
                        rows=rows,
                    )
                    print(
                        32000000 + 10 * w + sample,
                        w,
                        sample,
                        branch,
                        json.dumps(o, separators=(",", ":")),
                        sep="\t",
                        file=out,
                    )


def price():
    d = "target/opus/blockfish-engine/src/ai/flux"
    cmd = [
        "target/opus/target/release/examples/tastes",
        d + "/leaf.bin+" + d + "/net.bin",
        "2",
        "price",
    ]
    lines = Path("target/requests").read_text().splitlines(True)

    def run(k):
        part = lines[k::4]
        with open("target/part" + str(k), "w") as f:
            subprocess.run(cmd, input="".join(part), text=True, stdout=f, check=True)

    with ThreadPoolExecutor(4) as workers:
        list(workers.map(run, range(4)))
    parts = [
        Path("target/part" + str(k)).read_text().splitlines(True) for k in range(4)
    ]
    with open("target/prices", "w") as f:
        for i, req in enumerate(lines):
            line = parts[i % 4][i // 4]
            assert line.startswith(req.rsplit("\t", 1)[0] + "\t")
            f.write(line)


if __name__ == "__main__":
    generate()
    if "price" in sys.argv:
        price()

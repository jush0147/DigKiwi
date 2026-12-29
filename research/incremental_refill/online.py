"""Query only selected exits. No access to the new table in live mode."""

import json
import subprocess
import sys

from factors import Second, Third, compile_all, priced
from model import bits, convert, details, join, short, t_support

idx = {e: [j for j, r in enumerate(details) if r[0] == e] for e in short}


def play(query):
    old = [t_support(j) for j in range(len(details))]
    y = [0] * len(old)
    weight = {e: join(old[j] for j in idx[e]).bit_count() for e in short}
    arms = compile_all(old, y)
    chosen = 0
    count = 0
    rows = 0
    while True:
        lo = priced(arms, chosen, False)
        hi = priced(arms, chosen)
        if lo == hi:
            print("closed", lo, "queries", count, "S paths", rows, "exits", list(bits(chosen)))
            return chosen
        assert lo < hi
        a = next(f for f in arms if f.val(chosen) == hi)
        # If an unqueried exit were worthless, how far would this first move fall?
        # No unknown y is supplied. Break ties by old support, then exit ID.
        drop, e = min(
            (a.val(chosen | 1 << e), -weight[e], e) for e in bits(a.mask & ~chosen) if weight[e]
        )[::2]
        block = idx[e]
        for j, entry in zip(block, query(e, block), strict=True):
            y[j] = join(convert(j, entry))
            assert not y[j] & ~old[j]
        rows += len(block)
        count += 1
        print(
            count,
            "bounds",
            lo,
            hi,
            "first",
            a.id,
            "query",
            e,
            "zero",
            drop,
            "rows",
            len(block),
            flush=True,
        )
        changed = 0
        for b in a.bs:
            for k, c in enumerate(b.cs):
                if c.mask & (1 << e):
                    b.cs[k] = Third(c.idx, c.dd, c.hidden, old, y)
                    changed += 1
        assert changed == 1
        Second.table.cache_clear()
        chosen |= 1 << e


if __name__ == "__main__":
    if "live" in sys.argv:
        raw = open("target/data").readlines()
        with open("target/queries", "w") as out, open("target/online-log", "w") as log:

            def query(e, block):
                assert block == list(range(block[0], block[-1] + 1))
                x = subprocess.run(
                    ["target/release/incremental-refill", str(block[0])],
                    input="".join(raw[j] for j in block),
                    capture_output=True,
                    text=True,
                    check=True,
                )
                out.write(x.stdout)
                log.write(x.stderr)
                return map(json.loads, x.stdout.splitlines())

            play(query)
    else:
        raw = open("target/warm").readlines()
        play(lambda e, ids: (json.loads(raw[j]) for j in ids))

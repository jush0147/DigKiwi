"""Recompute each exit in isolation, as in one live dispatch."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

from online import idx

raw = open("target/data", "rb").readlines()
full = open("target/warm", "rb").readlines()


def solo(e):
    ids = idx[e]
    assert ids == list(range(ids[0], ids[-1] + 1))
    p = subprocess.run(
        ["target/release/incremental-refill", str(ids[0])],
        input=b"".join(raw[j] for j in ids),
        capture_output=True,
        check=True,
    )
    assert p.stdout == b"".join(full[j] for j in ids)
    return [e, json.loads(p.stderr)]


with ThreadPoolExecutor(max_workers=4) as pool:
    for row in pool.map(solo, sorted(idx)):
        print(json.dumps(row, separators=(",", ":")), flush=True)

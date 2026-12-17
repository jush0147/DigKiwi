"""One independent formal rollout per training opening, no forced moves."""
import csv
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from validate import out, race

bank = out.parent / "route_bank"
dest = out / "recall"


def panel():
    with (bank / "index.csv").open() as f:
        rows = {int(r["index"]): r for r in csv.DictReader(f)
                if int(r["saved"]) or r["certified"] == "True"}
    assert len(rows) == 523
    return rows


def play(i):
    key = f"digkiwi/train-full-v1/{i}".encode()
    source = str(int.from_bytes(hashlib.sha256(key).digest()[:8], "big"))
    race(dest / f"{i:04}.gz", source, "trained")


if __name__ == "__main__":
    dest.mkdir(exist_ok=True)
    shard = int(sys.argv[2])
    assert 0 <= shard < 20
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play, sorted(panel())[shard::20]))

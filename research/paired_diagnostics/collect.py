"""Replay all high-progress prefixes from the development corpus, in draw order."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess

from corpus import records

CODES = dict(Left="L", Right="R", CW="C", CCW="W", Rot180="2", SD="S", HD="H", Hold="O")
SUFFIXES = ("kite", "wide", "pivot", "surge")


def selected():
    return [r for r in records() if r["cleared_at_100"] >= 59]


def path_hash(moves):
    # Neon truncates each key sequence to 31 inputs before hashing.
    h = 0xcbf29ce484222325
    for m in moves:
        for c in "".join(CODES[k] for k in m["keys"][:31]) + "\n":
            h = ((h ^ ord(c)) * 0x100000001b3) % 2**64
    return f"{h:016x}"


def check(r, replay):
    prefix = replay["prefix"]
    src = r["strategy"]
    assert (replay["seed"], prefix["arm"], prefix["pieces"], prefix["cleared"]) == (
        r["seed"], src, 100, r["cleared_at_100"])
    assert len(prefix["moves"]) == 100
    arms = replay["suffixes"]
    assert [s["arm"] for s in arms] == list(SUFFIXES) + (["flux"] if src == "flux" else [])
    start = arms[0]["moves"][0]["observation"]
    assert start["locked"] == 100 and start["remaining"] == 100 - prefix["cleared"]
    for s in arms:
        assert s["moves"][0]["observation"] == start
        full = prefix["moves"] + s["moves"]
        assert len(full) == s["pieces"] and s["status"] in ("limit", "finish", "topout", "no_move")
        assert (s["status"] == "finish") == (s["cleared"] == 100)
        assert all(m["observation"]["locked"] == i and len(m["observation"]["next"]) == 5
                   and m["keys"][-1] == "HD" for i, m in enumerate(full))
        if s["arm"] != src:
            assert s["pieces"] <= 175
            continue
        for k in ("status", "pieces", "cleared"):
            assert s[k] == r[k], (r["seed"], k)
        assert sum(len(m["keys"]) for m in full) == r["inputs_total"]
        assert sum(m["keys"][0] == "Hold" for m in full) == r["holds"]
        assert path_hash(full) == r["paths_hash"], r["seed"]
        for t in (100, 140, 161):
            assert 100 - full[t]["observation"]["remaining"] == r[f"cleared_at_{t}"]


def run(binary, folder):
    folder.mkdir(exist_ok=True, parents=True)

    def one(r):
        path = folder / f"{r['seed']}-{r['strategy']}.json.gz"
        if path.exists():
            raw = gzip.decompress(path.read_bytes())
        else:
            raw = subprocess.check_output([binary, r["seed"], r["strategy"]])
        check(r, json.loads(raw))
        if not path.exists():
            path.write_bytes(gzip.compress(raw, mtime=0))
        return raw

    with ThreadPoolExecutor(4) as pool, gzip.open(folder / "replays.jsonl.gz", "wb") as f:
        for i, raw in enumerate(pool.map(one, selected())):
            f.write(raw)
            if i % 10 == 0:
                print(i+1, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("folder", type=Path)
    run(**vars(parser.parse_args()))

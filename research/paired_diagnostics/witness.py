"""Recompute every <=165 development path through the public JSON interface."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess


def run(release, folder):
    paths = []
    with gzip.open(folder/"replays.jsonl.gz") as f:
        for r in map(json.loads, f):
            prefix = r["prefix"]
            for suffix in r["suffixes"]:
                if suffix["status"] != "finish" or suffix["pieces"] > 165:
                    continue
                sequence = []
                for part in [prefix, suffix]:
                    # No seed, timing, host counters or later observations in each request.
                    moves = part["moves"]
                    payload = "".join(json.dumps(m["observation"])+"\n" for m in moves)
                    data = subprocess.check_output([release/"digkiwi-decide","--strategy",part["arm"]],
                                                   input=payload, text=True)
                    for m, d in zip(moves,map(json.loads,data.splitlines()),strict=True):
                        assert d["inputs"] == m["keys"]
                        sequence.append(m["keys"])
                digest = sha256(json.dumps(sequence,separators=(",",":")).encode()).hexdigest()
                paths.append(dict(seed=r["seed"],source=prefix["arm"],digs=prefix["cleared"],
                                  suffix=suffix["arm"],locks=len(sequence),
                                  keys=sum(map(len,sequence)),keys_sha256=digest))
    (folder/"witness.json").write_text(json.dumps(paths,indent=2)+"\n")
    print(paths)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("folder", type=Path)
    run(**vars(parser.parse_args()))

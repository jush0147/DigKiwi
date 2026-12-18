"""Freeze first. Assign every game before running any. Resume without replacement."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess

SIZES = {"kite":480, "wide":480, "flux":240, "crest":240,
         "span":120, "surge":120, "mean":120, "lift":120, "tilt":120}
N = max(SIZES.values())


def jobs():
    # Interleave the three comparisons across the fixed list of indices.
    for j in range(N//4):
        for offset in range(4):
            i = j + offset*(N//4)
            for arm, n in SIZES.items():
                if i < n:
                    yield i, arm


def name(i, arm):
    return f"{i:03}-{arm}.jsonl.gz"


def check(blob, seed, arm):
    end = json.loads(blob.splitlines()[-1])
    assert end["strategy"] == arm and end["seed"] == seed
    assert end["source"] == "reject" and end["limit"] == 175 and end["bound"] is None
    assert end["status"] in ("finish", "limit", "topout", "no_move")
    assert end["pieces"] <= 175
    assert end["status"] != "limit" or end["pieces"] == 175
    return end


def main(binary, folder, draw=None, resume=False):
    binary = binary.resolve(strict=True)
    digest = sha256(binary.read_bytes()).hexdigest()
    folder.mkdir(parents=True, exist_ok=resume)
    meta = folder / "draw.json"
    if resume:
        assert draw is None
        data = json.loads(meta.read_bytes())
        assert digest == data["binary_sha256"]
    else:
        if draw:
            data = json.loads(draw.read_bytes())
        else:
            commit = subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip()
            subprocess.run(["git","diff","--exit-code","HEAD"],check=True)
            data = dict(freeze=commit, time=datetime.now(timezone.utc).isoformat(),
                        binary_sha256=digest, sizes=SIZES,
                        seeds=[str(secrets.randbits(64)) for _ in range(N)])
        meta.write_text(json.dumps(data, indent=2)+"\n")
    assert data["sizes"] == SIZES and len(data["seeds"])==N

    def one(pair):
        i, arm = pair
        seed = data["seeds"][i]
        path = folder / name(i,arm)
        if path.exists():
            check(gzip.decompress(path.read_bytes()),seed,arm)
            return
        blob = subprocess.check_output([binary, "--strategy", arm, "--seed", seed,
                                       "--limit","175","--trace"])
        check(blob,seed,arm)
        tmp = path.with_suffix(".partial")
        tmp.write_bytes(gzip.compress(blob, mtime=0))
        tmp.replace(path)
        print(i,arm,flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one,jobs()))


if __name__ == "__main__":
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--draw",type=Path)
    p.add_argument("--resume",action="store_true")
    main(**vars(p.parse_args()))

"""Run each pre-assigned seed in every arm. Never replay just the survivors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess

N = 180
ARMS = ("flux", "kite", "sail", "wide", "dart", "shield")


def collect(binary, folder, draw=None):
    binary = binary.resolve(strict=True)
    folder.mkdir(parents=True, exist_ok=False)
    if draw is None:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        subprocess.run(["git", "diff", "--exit-code", "HEAD"], check=True)
        manifest = dict(freeze=commit, time=datetime.now(timezone.utc).isoformat(),
                        binary_sha256=sha256(binary.read_bytes()).hexdigest(),
                        seeds=[str(secrets.randbits(64)) for _ in range(N)])
    else:
        manifest = json.loads(draw.read_bytes())
    (folder / "draw.json").write_text(json.dumps(manifest, indent=2) + "\n")
    run(binary, folder, manifest["seeds"], ARMS)


def run(binary, folder, seeds, arms):
    def game(pair):
        i, arm = pair
        args = [binary, "--seed", seeds[i], "--strategy", arm, "--trace", "--limit", "161"]
        path = folder / f"{i:03}-{arm}.jsonl.gz"
        if path.exists():
            return
        trace = subprocess.check_output(args)
        end = json.loads(trace.splitlines()[-1])
        assert end["seed"] == seeds[i] and end["strategy"] == arm
        assert end["source"] == "reject" and end["bound"] is None
        path.write_bytes(gzip.compress(trace, mtime=0))
        print(i, arm, end["status"], flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(game, [(i, a) for i in range(len(seeds)) for a in arms]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--draw", type=Path)
    collect(**vars(p.parse_args()))

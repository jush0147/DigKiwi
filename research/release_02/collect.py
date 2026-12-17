"""Create a post-freeze draw or reproduce all 40 games from a saved draw."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import secrets
import subprocess

ARMS = ("bc4", "flux", "kite", "tilt")
N = 10


def collect(binary, directory, previous=None):
    binary = binary.resolve(strict=True)
    directory.mkdir(parents=True, exist_ok=False)
    if previous:
        draw = json.loads(previous.read_text())
    else:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        subprocess.run(["git", "diff", "--exit-code", "HEAD"], check=True)
        draw = dict(freeze=commit, binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                    seeds=[str(secrets.randbits(64)) for _ in range(N)])
    assert len(draw["seeds"]) == N
    (directory / "draw.json").write_text(json.dumps(draw, indent=2) + "\n")

    def run(job):
        i, arm = job
        seed = draw["seeds"][i]
        cmd = [binary, "--strategy", arm, "--seed", seed, "--limit", "300", "--trace"]
        blob = subprocess.check_output(cmd)
        end = json.loads(blob.splitlines()[-1])
        assert (end["strategy"], end["seed"]) == (arm, seed)
        (directory / f"{i:02}-{arm}.jsonl.gz").write_bytes(gzip.compress(blob, mtime=0))
        print(i, arm, end["status"], end["pieces"], flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(run, [(i, a) for a in ARMS for i in range(N)]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--draw", type=Path)
    args = parser.parse_args()
    collect(args.binary, args.directory, args.draw)

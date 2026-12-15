"""Run both frozen builds in separate directories containing models/spatial_bc4.txt."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SEEDS = [int.from_bytes(hashlib.sha256(f"DigKiwi/c4063bb/duel32/v1/{i}".encode()).digest()[:8], "big") for i in range(32)]
assert len(set(SEEDS)) == 32 and 1234567 not in SEEDS
HASHES = {
    "bc4": "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
    "fit": "4ead5d2c29bdbf78ff767ee41b43d4df6e66bcc7d27a07753f00fe31a996c839",
}


def play(job):
    i, arm = job
    folder = Path(sys.argv[1]).resolve() / arm
    dest = ROOT / "raw" / f"{i:02}-{arm}.jsonl.gz"
    if dest.exists():
        return
    assert hashlib.sha256((folder / "models/spatial_bc4.txt").read_bytes()).hexdigest() == HASHES[arm]
    cmd = ["./digkiwi-hunt", str(SEEDS[i]), "uniform", "full", "on", "margin"]
    data = subprocess.check_output(cmd, cwd=folder, stdin=subprocess.DEVNULL)
    end = json.loads(data.splitlines()[-1])
    print(i, arm, end, flush=True)
    temp = dest.with_suffix(".tmp")
    temp.write_bytes(gzip.compress(data, mtime=0))
    temp.replace(dest)


if __name__ == "__main__":
    (ROOT / "raw").mkdir(exist_ok=True)
    indices = [int(s) for s in sys.argv[2:]] or range(32)
    jobs = [(i, arm) for i in indices for arm in (("fit", "bc4") if i % 2 else ("bc4", "fit"))]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(play, jobs))

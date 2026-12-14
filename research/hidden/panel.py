"""Build one embedded model per process and preserve the runner's raw output."""

import gzip
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from brain import FAMILIES, GAINS, INPUTS, make, parent_weights
from phase import CUTS, TESTS
from phase import make as phase_make

REV = "7945702d43f4b29890558455e2d4617ab03c709b"
runner = Path("runner").resolve()
out = Path("out").resolve()
rel = Path("models/spatial_bc4.txt")


def attempt(d, mode):
    p = subprocess.run(
        ["./digkiwi-hunt", "1234567", "uniform", mode, "on", "margin"],
        cwd=d,
        check=True,
        stdout=subprocess.PIPE,
    )
    (out / (d.name + ".jsonl.gz")).write_bytes(gzip.compress(p.stdout, mtime=0))
    result = json.loads(p.stdout.splitlines()[-1])
    data = dict(
        result,
        variant=d.name,
        model=sha256((d / rel).read_bytes()).hexdigest(),
        executable=sha256((d / "digkiwi-hunt").read_bytes()).hexdigest(),
    )
    print("ATTEMPT", json.dumps(data), flush=True)
    (out / (d.name + ".json")).write_text(json.dumps(data) + "\n")


if __name__ == "__main__":
    mode = "full" if "--full" in sys.argv else "161"
    if "--inputs" in sys.argv:
        family = list(INPUTS)[int(sys.argv[1])]
        variants = [f"{family}-{g:.2f}" for g in (0.40, 0.80, 1.25, 1.80)]
    elif mode == "full":
        variants = sys.argv[1].split(",")
    else:
        staged = "--phase" in sys.argv
        family = (list(TESTS) if staged else FAMILIES)[int(sys.argv[1])]
        variants = [f"{family}-{g:.2f}" for g in (CUTS if staged else GAINS)]
    assert (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=runner)
        .decode()
        .strip()
        == REV
    )
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=runner, check=True)
    original = (runner / rel).read_bytes()
    parent = parent_weights()
    out.mkdir(exist_ok=True)
    work = []
    try:
        with ThreadPoolExecutor(4) as pool:
            for variant in variants:
                family, param = variant.split("-")
                gain = float(param)
                staged = gain in CUTS
                d = Path("jobs") / variant
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                model = (phase_make if staged else make)(parent, family, gain)
                (d / rel).write_bytes(model)
                (runner / rel).write_bytes(model)
                subprocess.run(
                    [
                        "cargo",
                        "build",
                        "--locked",
                        "--release",
                        "-p",
                        "blockfish",
                        "--features",
                        "block-stacker,zero-profile",
                        "--bin",
                        "digkiwi-hunt",
                    ],
                    cwd=runner,
                    check=True,
                    env=dict(os.environ, RUSTFLAGS="-C target-cpu=x86-64-v3"),
                )
                shutil.copy2(runner / "target/release/digkiwi-hunt", d)
                work.append(pool.submit(attempt, d, mode))
            for future in work:
                future.result()
    finally:
        (runner / rel).write_bytes(original)

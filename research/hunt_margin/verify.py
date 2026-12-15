"""Build a clean copy of the pinned Runner and verify the archived attempt."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "7945702d43f4b29890558455e2d4617ab03c709b"
MODEL = Path("models/spatial_bc4.txt")
DIGEST = "4ead5d2c29bdbf78ff767ee41b43d4df6e66bcc7d27a07753f00fe31a996c839"


def refit(work, release):
    # A fresh Cargo target contains one release artifact per dependency.
    deps = release / "deps"
    flags = shlex.split(os.environ.get("RUSTFLAGS", ""))
    for name in ("blockfish", "block_stacker", "serde_json"):
        lib, = deps.glob(f"lib{name}-*.rlib")
        flags.extend(["--extern", f"{name}={lib}"])
    probe, fitted = work / "mine", work / "refit.txt"
    subprocess.run([
        "rustc", "--edition=2021", "-O", "-L", f"dependency={deps}", *flags,
        HERE / "mine.rs", "-o", probe,
    ], check=True)
    subprocess.run(
        [sys.executable, HERE / "fit.py", probe, fitted],
        env=dict(os.environ, OPENBLAS_NUM_THREADS="1"), check=True,
    )
    if fitted.read_bytes() != (ROOT / MODEL).read_bytes():
        raise ValueError("refitted model differs from the committed weights")
    print("Refit matches byte for byte", flush=True)


def normalized(trace):
    for line in trace.splitlines():
        record = json.loads(line)
        record.pop("cpu_us", None)
        for stage in record.get("profile", {}).get("stages", []):
            stage[1] = 0
        yield record


def check(work, train):
    archive = work / "base.tar"
    subprocess.run(["git", "archive", "-o", archive, BASE], cwd=ROOT, check=True)
    source = work / "source"
    source.mkdir()
    subprocess.run(["tar", "-xf", archive], cwd=source, check=True)
    shutil.copyfile(ROOT / MODEL, source / MODEL)
    if hashlib.sha256((source / MODEL).read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected model SHA-256")
    target = work / "target"
    subprocess.run([
        "cargo", "build", "--release", "--locked", "--target-dir", target,
        "-p", "blockfish", "--features", "block-stacker,zero-profile",
        "--bin", "digkiwi-hunt",
    ], cwd=source, check=True)
    release = target / "release"
    runner = release / "digkiwi-hunt"
    trace = subprocess.check_output(
        [runner, "1234567", "uniform", "161", "on", "margin"],
        cwd=source, stdin=subprocess.DEVNULL,
    )
    end = json.loads(trace.splitlines()[-1])
    print(end, flush=True)
    if (end["status"], end["pieces"], end["cleared"]) != ("finish", 160, 100):
        raise ValueError("unexpected result")
    with gzip.open(HERE / "attempt.jsonl.gz", "rb") as saved:
        for line, (current, reference) in enumerate(
            zip(normalized(trace), normalized(saved.read()), strict=True), 1
        ):
            if current != reference:
                raise ValueError(f"trace differs at line {line}")
    audit = subprocess.check_output(
        [runner, "1234567", "uniform", "audit", "on", "margin"],
        cwd=source, input=trace,
    )
    if list(normalized(audit))[-1] != list(normalized(trace))[-1]:
        raise ValueError("audit result differs")
    print("Full trace and Runner audit match", flush=True)
    if train:
        refit(work, release)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refit", action="store_true", help="also regenerate the model")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), args.refit)

"""Replay the packaged logs through the original runner's physics test."""

import csv
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from trials import REV
from verify import HERE, digest


def main():
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("Usage: python3 -B replay.py RUNNER LOGS")
    runner, logs = map(Path, sys.argv[1:])
    assert (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=runner)
        .decode()
        .strip()
        == REV
    )
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "HEAD",
            "--",
            "blockfish-engine",
            "block-stacker",
        ],
        cwd=runner,
        check=True,
    )
    sys.path.insert(0, str((runner / "research/astra_joint").resolve()))
    from analyze import check_log

    files = []
    with (HERE / "results.csv").open() as f:
        for row in csv.DictReader(f):
            for mode, key in [("161", "cap_sha256"), ("full", "full_sha256")]:
                path = logs / row["id"] / (mode + ".jsonl.gz")
                raw = gzip.decompress(path.read_bytes())
                assert digest(raw) == row[key]
                header, *turns, end = map(json.loads, raw.splitlines())
                check_log([t.get("stop", t) for t in turns], header["limit"], True)
                assert end["pieces"] == int(row["locks" if mode == "161" else "finish"])
                files.append(path)
    # replay_joint reads exactly six files. These are slots, not source labels.
    slots = [
        f"{mode}-{i}-{arm}.gz"
        for i in (0, 1)
        for mode, arm in (("161", "u"), ("161", "j"), ("full", "j"))
    ]
    for start in range(0, len(files), 6):
        batch = files[start : start + 6]
        with tempfile.TemporaryDirectory() as folder:
            for i, slot in enumerate(slots):
                path = batch[i % len(batch)]
                print(
                    slot,
                    path.relative_to(logs),
                    "repeat" if i >= len(batch) else "",
                    flush=True,
                )
                shutil.copyfile(path, Path(folder) / slot)
            subprocess.run(
                [
                    "cargo",
                    "test",
                    "--release",
                    "--locked",
                    "-p",
                    "blockfish",
                    "--features",
                    "block-stacker,zero-profile",
                    "--bin",
                    "digkiwi-hunt",
                    "replay_joint",
                    "--",
                    "--ignored",
                    "--nocapture",
                ],
                env=dict(
                    os.environ, J1_DIR=folder, RUSTFLAGS="-C target-cpu=x86-64-v3"
                ),
                cwd=runner,
                check=True,
            )
    print(
        "Verified panel decisions, preview, bag, non-O bounds and key replays:",
        len(files),
    )


if __name__ == "__main__":
    main()

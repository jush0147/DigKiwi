"""Build each runner from the same clean revision in a disposable checkout."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from frozen import HASHES, RUNNER, digest, inputs, weights

FLAGS = "-C target-cpu=x86-64-v3"
OPTS = [
    "--release",
    "--locked",
    "-p",
    "blockfish",
    "--features",
    "block-stacker,zero-profile",
    "--bin",
    "digkiwi-hunt",
]
REL = Path("models/spatial_bc4.txt")


def build(tree, out):
    tree = Path(tree).resolve()
    out = Path(out).resolve()
    inputs()

    def capture(*args):
        return subprocess.check_output(args, cwd=tree, text=True).strip()

    assert capture("git", "rev-parse", "HEAD") == RUNNER
    assert not capture("git", "status", "--porcelain", "--untracked-files=no")
    old = (tree / REL).read_bytes()
    assert digest(old) == HASHES["BC4"]
    meta = {
        "runner": RUNNER,
        "rustc": capture("rustc", "-Vv"),
        "cargo": capture("cargo", "-V"),
        "flags": FLAGS,
        "options": OPTS,
        "models": HASHES,
        "executables": {},
    }
    try:
        for model, data in weights().items():
            d = out / model
            (d / REL).parent.mkdir(exist_ok=True, parents=True)
            (d / REL).write_bytes(data)
            (tree / REL).write_bytes(data)
            subprocess.run(
                ["cargo", "build", *OPTS],
                cwd=tree,
                env=dict(
                    os.environ, RUSTFLAGS=FLAGS, CARGO_TARGET_DIR=str(tree / "target")
                ),
                check=True,
            )
            exe = d / "digkiwi-hunt"
            shutil.copy2(tree / "target/release/digkiwi-hunt", exe)
            meta["executables"][model] = digest(exe.read_bytes())
    finally:
        (tree / REL).write_bytes(old)
    assert not capture("git", "diff", "HEAD", "--name-only")
    assert len(set(meta["executables"].values())) == len(HASHES)
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))


if __name__ == "__main__":
    build(*sys.argv[1:])

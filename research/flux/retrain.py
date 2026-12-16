"""Reproduce models/flux.txt from synthetic caps only, in a separate build."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    repo = Path(__file__).resolve().parents[2]
    output = Path(sys.argv[1]).resolve()
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix="retrain-") as work:
        tree = Path(work)
        for folder in ("support", "blockfish-engine", "block-stacker", "blockfish-client"):
            shutil.copytree(repo / folder, tree / folder, ignore=shutil.ignore_patterns("target"))
        for file in ("Cargo.toml", "Cargo.lock"):
            shutil.copy(repo / file, tree / file)

        # Use the deployed geometry, but make all trained weights unavailable.
        # Only the empty placeholder is needed by the Search constructor.
        (tree / "models").mkdir()
        (tree / "models/flux.txt").write_text("0 " * 4096)
        module = tree / "blockfish-engine/src/ai/flux"
        module.mkdir(exist_ok=True)
        shutil.copy(Path(__file__).with_name("train.rs"), module)
        with module.with_suffix(".rs").open("a") as f:
            f.write("\n#[cfg(test)] mod train;\n")
        subprocess.run(
            ["cargo", "test", "--locked", "--release", "-j1", "-p", "blockfish",
             "--features", "flux", "--lib", "rebuild_flux", "--", "--ignored", "--nocapture"],
            env={**os.environ, "CARGO_TARGET_DIR": str(tree / "target"),
                 "FLUX_OUTPUT": str(output)}, cwd=tree, check=True)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), flush=True)
    if (repo / "models/flux.txt").read_bytes() != output.read_bytes():
        raise ValueError("retraining did not match the frozen model")


if __name__ == "__main__":
    main()

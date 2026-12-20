"""Run from the repository root. No network, no browser, no live inputs."""
from pathlib import Path
import argparse
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DATA = Path("target/bag_cap")
BUILD = DATA / "build"
SUFFIX = ".exe" if os.name == "nt" else ""
CARGO = ["--offline", "--locked", "--release", "-p", "blockfish"]
RESEARCH = ["--features", "decision", "--example", "bag_cap"]
BENCH = BUILD / "release" / "examples" / ("bag_cap" + SUFFIX)


def py(name, *args):
    subprocess.run([sys.executable, HERE / name, *args], check=True)


def replay(kind, spec, targets, modes, nodes):
    cmd = [BENCH, DATA / f"{kind}.jsonl", targets, modes, "2", str(nodes), "14"]
    with (DATA / f"{kind}-{spec}.csv").open("wb") as dest:
        subprocess.run(cmd, stdout=dest, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["archive", "public", "local"])
    parser.add_argument("--logs", type=Path, help="only for local field logs")
    parser.add_argument("--play", type=Path, help="optional frozen digkiwi-play for public")
    args = parser.parse_args()
    if args.kind == "local" and not args.logs:
        parser.error("Use --logs to select an existing directory of field logs")
    os.environ["CARGO_TARGET_DIR"] = str(BUILD.resolve())
    DATA.mkdir(exist_ok=True, parents=True)
    for task in ["test", "build"]:
        subprocess.run(["cargo", task, *CARGO, *RESEARCH], check=True)
    if args.kind == "public":
        if not args.play:
            subprocess.run(["cargo", "build", *CARGO, "--features", "convert-study,block-stacker",
                            "--bin", "digkiwi-play"], check=True)
        py("generate.py", args.play or BUILD / "release" / ("digkiwi-play" + SUFFIX))
    py("panel.py", args.kind, *(["--logs", args.logs] if args.kind == "local" else []))
    targets = "159,161" if args.kind == "archive" else "159,161,166"
    replay(args.kind, "fast", targets, "src,known,wild,bag,frag", 2000)
    replay(args.kind, "combo", targets, "ck,cw,combo", 8192)
    if args.kind == "public":
        replay(args.kind, "deep", "159,166", "combo", 50000)
        replay(args.kind, "positive", "finish", "src,known,wild,bag,frag,ck,cw,combo", 8192)
    py("summarize.py", DATA, *([] if args.kind == "public" else [f"--{args.kind}"]))
    print("Aggregates", DATA / f"{args.kind}_summary.csv", DATA / f"{args.kind}_identity.csv")


if __name__ == "__main__":
    main()

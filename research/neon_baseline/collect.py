"""Replay the released 300 seeds with the audited binaries. No random draw."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREVIOUS = HERE.parent / "bounded/results/study.zip"
ENGINE = "1462a11b915f158e1dcd6ebe337dd9105810854e"
LEGACY = "22954253ea46c8ee4dbcd9284e5d004de96af1d1"
WINNER = "15818451016100473251"
CONTROL = "7458803121814958063"
KIND = "neon-regression-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def inputs(records):
    return sum(1 + (len(r["path"][1: - 1].split(", ")) if r["path"] != "[]" else 0)
               for r in records)


def run(binary, *args):
    return subprocess.check_output([binary, *args], cwd=ROOT)


def preflight(release):
    hunt, bounded = release / "digkiwi-hunt", release / "examples/bounded"
    won = run(hunt, WINNER, "uniform", "161", "on", "margin")
    _, *moves, end = map(json.loads, won.splitlines())
    if (end["status"], end["cleared"], len(moves), inputs(moves)) != ("finish", 100, 159, 729):
        raise ValueError("Flux control failed. Check binary version and features.")
    check = run(bounded, CONTROL, "tilt")
    *moves, end = map(json.loads, check.splitlines())
    if ((end["status"], end["pieces"], end["cleared"]) != ("limit", 161, 38)
            or moves[103]["path"] != "[Hold, CCW, Left, Left, Left]"
            or moves[104]["deadline"] != [" "] * 10):
        raise ValueError("Tilt high-board control failed. Check binary version and features.")
    return won


def collect(release, destination):
    release = release.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    git("diff", "--exit-code", ENGINE, "--", "block-stacker", "blockfish-engine",
        "support", "models", "Cargo.toml", "Cargo.lock",
        "research/bounded/session.py")
    # This import stays local. The historical replay verifier imports another run.py.
    sys.path.insert(0, str(HERE.parent / "bounded"))
    from run import jobs
    with ZipFile(PREVIOUS) as previous:
        draw = json.loads(previous.read("draw.json"))
    if draw["commit"] != LEGACY:
        raise ValueError("Wrong source draw")
    tasks = [(i, str(seed), arm) for k, i, seed, arm in jobs(draw["key"]) if k == "blind"]
    if len(tasks) != 900:
        raise ValueError("Expected all 900 paired attempts")
    binaries = {"hunt": release / "digkiwi-hunt", "bounded": release / "examples/bounded"}
    manifest = dict(kind=KIND, engine=ENGINE, original=LEGACY, source_archive=digest(PREVIOUS.read_bytes()),
                    started_utc=datetime.now(timezone.utc).isoformat(),
                    binary_sha256={k: digest(p.read_bytes()) for k, p in binaries.items()},
                    configs={"bounded": "reject", "flux-159": "uniform 161 on margin"}, hashes={})
    won = preflight(release)

    def attempt(job):
        i, seed, arm = job
        raw = run(binaries["bounded"], seed, arm)
        end = json.loads(raw.splitlines()[-1])
        if (end["seed"], end["arm"]) != (seed, arm):
            raise ValueError(job)
        return f"corrected-{i:03}-{arm}.jsonl.gz", raw

    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "x") as out:
        def store(name, raw):
            blob = gzip.compress(raw, compresslevel=6, mtime=0)
            manifest["hashes"][name] = digest(blob)
            out.writestr(name, blob)

        store("flux-159.jsonl.gz", won)
        with ThreadPoolExecutor(4) as pool:
            for n, (name, raw) in enumerate(pool.map(attempt, tasks), 1):
                store(name, raw)
                if n % 60 == 0:
                    print(n, name, datetime.now(timezone.utc).isoformat(), flush=True)
        if any(digest(p.read_bytes()) != manifest["binary_sha256"][k] for k, p in binaries.items()):
            raise ValueError("Binary changed during collection")
        out.writestr("manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    collect(*map(Path, sys.argv[1:]))

"""Freeze before running. A restart uses the existing draw and completed files."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import time

ARMS = ("flux", "kite", "tilt")
SESSIONS = 60
STARTS = 5
GROUPS = 16
PARTICLES = 56
TILT = 1.65
ORIGINAL = "22954253ea46c8ee4dbcd9284e5d004de96af1d1"
ROOT = Path(__file__).resolve().parents[2]
ENVIRONMENT_FILES = (
    "block-stacker/src/stacker.rs", "block-stacker/src/ruleset.rs", "block-stacker/src/random.rs",
    "blockfish-engine/src/shape.rs", "blockfish-engine/src/finesse.rs",
    "support/guideline.json", "support/test/srs-shape-table.json",
    "research/bounded/session.py",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment():
    """Version the physical rules and clock separately from search changes."""
    return {path: sha(ROOT / path) for path in ENVIRONMENT_FILES}


def check_draw(draw):
    # Only the historical protocol predates the environment record.
    if draw["commit"] == ORIGINAL:
        if "environment" in draw:
            raise ValueError("Inconsistent legacy study version")
    elif (draw.get("environment") != environment() or draw.get("source") != "reject"
          or draw.get("kind") != "bounded-random-v2"):
        raise ValueError("Different simulator or study type. Use the matching checkout.")


def stream(key, domain, count):
    raw = hashlib.shake_256(b"bounded-1/" + domain.encode() + bytes.fromhex(key)).digest(8*count)
    return struct.unpack(f"<{count}Q", raw)


def jobs(key):
    # Pair all move policies by environment. Cycle order to reduce timing drift.
    seeds = stream(key, "blind", SESSIONS * STARTS)
    assert len(set(seeds)) == len(seeds)
    for i, seed in enumerate(seeds):
        for j in range(len(ARMS)):
            yield "blind", i, seed, ARMS[(j+i) % len(ARMS)]
    # Independent systems for comparing model-based estimates.
    for i in range(GROUPS):
        for j in range(len(ARMS)):
            arm = ARMS[(i+j) % len(ARMS)]
            yield "split", i, stream(key, arm, GROUPS)[i], arm


def name(kind, i, arm):
    return f"{kind}-{i:03}-{arm}.jsonl.gz"


def main(root, release):
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "blockfish-engine",
                    "block-stacker", "support", "models", "research/bounded"], check=True)
    binaries = {"blind": release/"bounded", "split": release/"split_study"}
    identity = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                    kind="bounded-random-v2", environment=environment(), source="reject",
                    binaries={k: sha(p) for k, p in binaries.items()}, sessions=SESSIONS,
                    starts=STARTS, groups=GROUPS, particles=PARTICLES, tilt=TILT)
    manifest = root / "draw.json"
    if not manifest.exists():
        if any(root.iterdir()):
            raise ValueError("A fresh draw needs a clean directory without cached games")
        with manifest.open("x") as f:
            key = secrets.token_hex(32)
            json.dump(dict(**identity, key=key, utc=datetime.now(timezone.utc).isoformat()), f, indent=2)
            f.write("\n")
    saved = json.loads(manifest.read_text())
    if any(saved.get(k) != v for k, v in identity.items()):
        raise ValueError("Cannot resume with a different commit, environment or binary")
    print(saved, flush=True)

    def execute(job):
        kind, i, seed, arm = job
        path = root/name(kind, i, arm)
        if not path.exists():
            args = [] if kind == "blind" else [str(PARTICLES), str(TILT)]
            blob = subprocess.check_output([binaries[kind], str(seed), *args, arm])
            end = json.loads(blob.splitlines()[-1])
            if kind == "blind":
                assert end["seed"] == str(seed) and end["arm"] == arm
            else:
                assert end["locks"] == 161 or end["norm"] == 0.
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(blob, compresslevel=6, mtime=0))
            tmp.replace(path)
        return path.name, sha(path)

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=4) as pool:
        report = {}
        for i, (filename, digest) in enumerate(pool.map(execute, jobs(saved["key"])), 1):
            report[filename] = digest
            if i % 30 == 0 or filename.startswith("split"):
                print(i, filename, round(time.monotonic()-start), flush=True)
    (root/"hashes.json").write_text(json.dumps(report, indent=1, sort_keys=True)+"\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main(*map(Path, sys.argv[1:]))

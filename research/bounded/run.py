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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
                    binaries={k: sha(p) for k, p in binaries.items()}, sessions=SESSIONS,
                    starts=STARTS, groups=GROUPS, particles=PARTICLES, tilt=TILT)
    manifest = root / "draw.json"
    if not manifest.exists():
        with manifest.open("x") as f:
            key = secrets.token_hex(32)
            json.dump(dict(**identity, key=key, utc=datetime.now(timezone.utc).isoformat()), f, indent=2)
            f.write("\n")
    saved = json.loads(manifest.read_text())
    assert all(saved[k] == v for k, v in identity.items())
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

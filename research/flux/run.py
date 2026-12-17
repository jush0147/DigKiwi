"""From repo root: python3 research/flux/run.py OUTPUT_DIR RELEASE_DIR.

The first invocation samples the key. Resume only with the same frozen tree
and binaries. Losing the machine does not lose the unprocessed draw stream.
"""
import concurrent.futures
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import resource
import secrets
import struct
import subprocess
import sys
import time

BASE = "7945702d43f4b29890558455e2d4617ab03c709b"
SIZE = 8192
WORKERS = 4
BLIND = 64


def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def draw(key, batch, part, count):
    domain = f"flux-v1/{batch}/{part}/".encode()
    return hashlib.shake_256(domain + bytes.fromhex(key)).digest(8 * count)


def cpu():
    t = resource.getrusage(resource.RUSAGE_CHILDREN)
    return t.ru_utime + t.ru_stime


def attempt(seed, prefix=None):
    data = subprocess.check_output(
        [runner, str(seed), "uniform", "161", "on", "margin"],
        stderr=subprocess.PIPE,
    )
    rows = [json.loads(x) for x in data.splitlines()]
    h, end = rows[0], rows[-1]
    assert h["seed"] == str(seed) and h["limit"] == 161 and not h["audit"]
    assert h["source"] == "uniform" and h["panel"] == "margin" and h["cache"] == "on"
    moves = [r for r in rows if "turn" in r]
    assert len(moves) == end["pieces"]
    assert any(z[0] == "flux" for z in moves[0]["profile"]["stages"])
    if prefix is not None:
        assert 100 - moves[112]["remaining"] == prefix
    if end["status"] == "finish":
        assert end["cleared"] == 100 and end["pieces"] <= 161
    blob = gzip.compress(data, compresslevel=6, mtime=0)
    (output / f"{seed}.jsonl.gz").write_bytes(blob)
    return dict(seed=str(seed), sha256=hashlib.sha256(blob).hexdigest(), **end)


def screen(raw):
    data = subprocess.check_output([screener], input=raw).splitlines()
    counts = json.loads(data[-1])
    assert sum(counts) == SIZE and len(counts) == 14
    passed = [list(map(int, r.split())) for r in data[:-1]]
    assert len(passed) == sum(counts[-3:])
    return dict(sha256=hashlib.sha256(raw).hexdigest(), counts=counts, late=passed)


def main():
    subprocess.run(["git", "diff", "--exit-code", BASE, "--", "block-stacker",
                    "blockfish-engine/src/bin/hunt.rs", "blockfish-engine/examples/support/formal.rs",
                    "models/spatial_bc4.txt"], check=True)
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "blockfish-engine",
                    "models", "research/flux/run.py"], check=True)
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "draw.json"
    identity = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip(),
                    runner=hashfile(runner), screen=hashfile(screener),
                    base=BASE, batch=SIZE * WORKERS, blind=BLIND)
    if not manifest.exists():
        key = secrets.token_hex(32)
        utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
        manifest.write_text(json.dumps(dict(identity, key=key, utc=utc), indent=2) + "\n")
    saved = json.loads(manifest.read_text())
    assert all(saved[k] == v for k, v in identity.items())
    key = saved["key"]
    print(saved, flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        wins = 0
        for batch in range(-1, 1024):
            name = "blind" if batch < 0 else f"{batch:04}"
            file = output / f"{name}.json"
            if file.exists():
                report = json.loads(file.read_text())
            else:
                start = time.monotonic()
                before = cpu()
                panels = []
                if batch == -1:
                    raw = draw(key, -1, 0, BLIND)
                    results = list(pool.map(attempt, struct.unpack(f"<{BLIND}Q", raw)))
                else:
                    panels = list(pool.map(screen, (draw(key, batch, p, SIZE) for p in range(WORKERS))))
                    accepted = [(s, d) for a in panels for s, g, d in a["late"] if g == 13]
                    results = list(pool.map(lambda t: attempt(*t), accepted))
                report = dict(batch=batch, panels=panels, games=results, cpu_s=cpu()-before,
                              wall_s=time.monotonic()-start)
                tmp = file.with_suffix(".tmp")
                tmp.write_text(json.dumps(report) + "\n")
                tmp.replace(file)
            wins += sum(g["status"] == "finish" for g in report["games"])
            print(name, round(report["wall_s"], 2), wins,
                  [(g["seed"], g["pieces"], g["cleared"]) for g in report["games"]], flush=True)
            if wins >= 2:
                break


if __name__ == "__main__":
    output, release = map(Path, sys.argv[1:])
    runner = release / "digkiwi-hunt"
    screener = release / "examples/flux_screen"
    main()

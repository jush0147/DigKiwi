"""Execute from repository root, with assertions. Each pool worker has one CPU child at a time."""
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import zipfile

DIR = Path(__file__).resolve().parent
FLUX = DIR.parent / "flux/evidence"
SOURCE = "cc6652dbc51ea374374bb30bbc9d1627b48ea4e4"
ARCHIVE = "be7ba2d5e764e61565506a9229c1fefbcf3a685e38735409b9c381bd354983d5"
BIN = Path("target/release")
RUNNER = BIN / "digkiwi-hunt"
OPEN = BIN / "examples/bc4_open"
GATES = BIN / "examples/bc4_gates"
GATE_COUNTS = [(0, 24), (6, 12), (14, 6), (30, 3), (56, 2), (88, 1)]
SIZE = 131072
KEY = json.loads((FLUX / "draw.json").read_text())["key"]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def draw(batch, part, n=8192):
    prefix = f"flux-v1/{batch}/{part}/".encode()
    return hashlib.shake_256(prefix + bytes.fromhex(KEY)).digest(8*n)


def inputs(z, block):
    raw = bytearray()
    for b in range(4*block, 4*block+4):
        panels = json.loads(z.read(f"{b:04}.json"))["panels"]
        for part in range(4):
            data = draw(b, part)
            assert digest(data) == panels[part]["sha256"]
            raw += data
    assert len(raw) == 8*SIZE
    return raw


def seed_at(raw, index):
    return struct.unpack_from("<Q", raw, 8*index)[0]


def blind(z):
    seeds = list(struct.unpack("<64Q", draw(-1, 0, 64)))
    assert seeds == [int(g["seed"]) for g in json.loads(z.read("blind.json"))["games"]]
    return seeds


def now():
    return datetime.now(timezone.utc).isoformat()


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def execute(args, data=b""):
    t, start = time.monotonic(), cpu()
    output = subprocess.check_output(args, input=data, stderr=subprocess.PIPE)
    return output, dict(cpu_s=cpu()-start, wall_s=time.monotonic()-t)


def save(path, blob):
    tmp = path.with_suffix(".partial")
    tmp.write_bytes(blob)
    tmp.replace(path)


def record(path, obj):
    save(path, (json.dumps(obj, separators=(",", ":"))+"\n").encode())


def opening(args):
    folder, block = args
    path = folder / f"open-{block:03}.json"
    if path.exists():
        return json.loads(path.read_text())
    with zipfile.ZipFile(FLUX / "study.zip") as z:
        raw = inputs(z, block)
    result, cost = execute([OPEN], raw)
    n, ranking = json.loads(result)
    assert n == SIZE and ranking and ranking == sorted(ranking)
    score, index, exits = ranking[0]
    obj = dict(block=block, n=n, input_sha256=digest(raw), rank_sha256=digest(result),
               eligible=len(ranking), score=score, index=index, paths=exits,
               seed=str(seed_at(raw, index)), **cost)
    save(path.with_suffix(".gz"), gzip.compress(result, mtime=0))
    record(path, obj)
    return obj


def bracket(args):
    folder, lane, seeds = args
    path = folder / f"gate-{lane}.json"
    if path.exists():
        return json.loads(path.read_text())
    raw, cost = execute([GATES], json.dumps(seeds).encode())
    trace = list(map(json.loads, raw.splitlines()))
    gates = [r for r in trace if isinstance(r, dict)]
    assert [(g["gate"], g["keep"]) for g in gates] == GATE_COUNTS
    finalists = [str(seeds[i]) for i in gates[-1]["order"]]
    assert len(finalists) == 2
    obj = dict(lane=lane, finalists=finalists, gates=gates, sha256=digest(raw), **cost)
    save(path.with_suffix(".gz"), gzip.compress(raw, mtime=0))
    record(path, obj)
    return obj


def play(args):
    folder, group, i, seed = args
    seed = str(seed)
    path = folder / f"{group}-{i:02}.json"
    if path.exists():
        saved = json.loads(path.read_text())
        assert saved["seed"] == seed
        return saved
    mode = "full" if group == "final" else "161"
    raw, cost = execute([RUNNER, seed, "uniform", mode, "on", "margin"])
    head, *records, end = map(json.loads, raw.splitlines())
    assert head["policy"] == "bc4-h10-b36-m-v1" and head["seed"] == seed
    moves = [r for r in records if "turn" in r]
    assert all(len(r["q"]) == 5 and all(s[0] != "flux" for s in r["profile"]["stages"])
               for r in moves)
    assert end["pieces"] == len(moves)
    assert end["status"] in ("excluded", "finish", "topout", "censored")
    if end["status"] == "finish":
        assert end["cleared"] == 100 and (mode == "full" or len(moves) <= 161)
    if group != "blind":
        gate = json.loads((folder / f"gate-{i}.json").read_text())
        idx = gate["gates"][-1]["order"][int(group == "audit")]
        panels = gzip.decompress((folder / f"gate-{i}.gz").read_bytes())
        prefix = [r for r in map(json.loads, panels.splitlines()) if isinstance(r, list) and r[0] == idx]
        assert len(prefix) == 89
        for r in prefix:
            move = moves[r[1]]
            assert (100-move["remaining"], move["selected"][5], move["nodes"], move["path"]) == (
                r[2], r[4], r[5], r[6])
    obj = dict(group=group, index=i, seed=seed, sha256=digest(raw), **end, **cost)
    save(path.with_suffix(".gz"), gzip.compress(raw, mtime=0))
    record(path, obj)
    print(group, i, seed, end, flush=True)
    return obj


def main(folder):
    assert __debug__
    subprocess.run(["git", "diff", "--exit-code", SOURCE, "--", "block-stacker", "support",
                    "blockfish-engine/examples/support/formal.rs", "blockfish-engine/src/bin/hunt.rs",
                    "models/spatial_bc4.txt", "research/flux/run.py"], check=True)
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "blockfish-engine",
                    "research/bc4_prefix/study.py", "research/bc4_prefix/PLAN.md"], check=True)
    assert digest((FLUX / "study.zip").read_bytes()) == ARCHIVE
    assert digest(Path("models/spatial_bc4.txt").read_bytes()) == (
        "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412")
    with zipfile.ZipFile(FLUX / "study.zip") as z:
        assert json.loads(z.read("draw.json"))["key"] == KEY
        controls = blind(z)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "manifest.json"
    identity = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip(),
                    archive=ARCHIVE, binaries={p.name:digest(p.read_bytes()) for p in (OPEN, GATES, RUNNER)})
    if not manifest.exists():
        record(manifest, dict(start=now(), **identity))
    saved = json.loads(manifest.read_text())
    assert all(saved[k] == v for k,v in identity.items())
    print(saved, flush=True)
    with ProcessPoolExecutor(4) as pool:
        opens = list(pool.map(opening, [(folder, b) for b in range(256)]))
        print("opened", sum(o["n"] for o in opens), "eligible", sum(o["eligible"] for o in opens),
              "CPU", sum(o["cpu_s"] for o in opens), now(), flush=True)
        seats = [[int(o["seed"]) for o in opens[lane::4]] for lane in range(4)]
        draws = list(pool.map(bracket, [(folder, i, s) for i,s in enumerate(seats)]))
        print("brackets", [d["cpu_s"] for d in draws], now(), flush=True)
        for j, group in enumerate(("final", "audit")):
            list(pool.map(play, [(folder, group, i, d["finalists"][j]) for i,d in enumerate(draws)]))
        list(pool.map(play, [(folder, "blind", i, s) for i,s in enumerate(controls)]))
    record(folder / "closed.json", dict(end=now()))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main(Path(sys.argv[1]))

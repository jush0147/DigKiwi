"""Pinned source manifests and exact membership checks for future studies."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
SOURCE = RESEARCH / "paired_eval"
ARMS = ("flux", "kite", "wide", "pivot")
DIGEST = "2de5fcac21f41b556fcd9ec14452f4bc9313e3e82950da09f4dc505b7992ff99"


def neon_seeds():
    manifest = json.loads((SOURCE / "draw.json").read_bytes())
    key = bytes.fromhex(manifest["key"])
    raw = hashlib.shake_256(b"digkiwi-paired-4p-v1/" + key).digest(8 * 5000)
    seeds = struct.unpack("<5000Q", raw)
    digest = hashlib.sha256("".join(f"{s}\n" for s in seeds).encode()).hexdigest()
    if (digest != DIGEST or digest != manifest["seeds_sha256"] or len(set(seeds)) != 5000
            or tuple(manifest["strategies"]) != ARMS):
        raise ValueError("Neon draw mismatch")
    return seeds


def records():
    """Validate every shard and every field in the merged file, in draw order."""
    seeds = neon_seeds()
    merged = SOURCE / "results/games_20000.csv.gz"
    if hashlib.sha256(merged.read_bytes()).hexdigest() != (
            "885c8ee94ba1a15a6a95a18fe27d72067f31e5ed825b6fe3298ea8534bacf787"):
        raise ValueError("unexpected Neon CSV")
    rows = {}
    for i in range(20):
        group = set(seeds[i * 250:(i + 1) * 250])
        with gzip.open(SOURCE / f"shards/shard_{i:02}.jsonl.gz", "rt") as f:
            for line in f:
                r = json.loads(line)
                key = (int(r["seed"]), r["strategy"])
                if key in rows or key[0] not in group or key[1] not in ARMS:
                    raise ValueError(f"duplicate or misplaced {key}")
                if r["status"] not in ("finish", "topout") or (
                        (r["status"] == "finish") != (r["cleared"] == 100)):
                    raise ValueError(f"unexpected terminal {key}")
                rows[key] = r
    ordered = [rows[s, a] for s in seeds for a in ARMS]
    with gzip.open(merged, "rt", newline="") as f:
        for orig, copy in zip(ordered, csv.DictReader(f), strict=True):
            if {k: str(v) for k, v in orig.items()} != copy:
                raise ValueError(f"shard mismatch {orig['seed']}")
    return ordered


def historical():
    with (RESEARCH/"neon_baseline/results/paired.csv").open() as f:
        bounded = {int(r["seed"]) for r in csv.DictReader(f)}
    key = bytes.fromhex(json.loads((RESEARCH/"bounded/results/draw.json").read_bytes())["key"])

    def stream(domain, n):
        raw = hashlib.shake_256(b"bounded-1/" + domain.encode() + key).digest(8*n)
        return set(struct.unpack(f"<{n}Q", raw))

    if len(bounded) != 300 or bounded != stream("blind",300):
        raise ValueError("Bounded draw mismatch")
    known = bounded | set(range(810000,810064))
    for arm in ("flux","kite","tilt"):
        known.update(stream(arm,16))
    for name, size in [("release_02",10), ("cpu_slack",180), ("tail_value",480), ("pivotal",180)]:
        seeds = json.loads((RESEARCH/name/"results/draw.json").read_bytes())["seeds"]
        if len(seeds) != size or len(set(seeds)) != size:
            raise ValueError(name)
        known.update(map(int,seeds))
    return known


def flux_blocks():
    # Regenerate the entire search, including rejected starts, in bounded memory.
    manifest = json.loads((RESEARCH/"flux/evidence/draw.json").read_bytes())
    if (manifest["batch"], manifest["blind"]) != (32768,64):
        raise ValueError("Flux draw mismatch")
    key = bytes.fromhex(manifest["key"])
    for batch in range(-1,1024):
        for part in range(1 if batch == -1 else 4):
            domain = f"flux-v1/{batch}/{part}/".encode()
            n = 64 if batch == -1 else 8192
            raw = hashlib.shake_256(domain + key).digest(n*8)
            yield struct.unpack(f"<{n}Q",raw)


def valid_ids(words):
    if not isinstance(words,(list,tuple)) or not words:
        raise ValueError("expected a nonempty list")
    ids = set()
    for word in words:
        if type(word) not in (int,str) or not str(word).isascii() or not str(word).isdecimal():
            raise ValueError("expected decimal u64")
        seed = int(word)
        if seed >= 2**64 or seed in ids:
            raise ValueError("duplicate or out-of-range seed")
        ids.add(seed)
    return ids


def check_history(ids):
    prior = historical()
    if not ids.isdisjoint(prior):
        raise ValueError("historical draw reuse")
    for block in flux_blocks():
        if not ids.isdisjoint(block):
            raise ValueError("Flux draw reuse")
    return len(prior)


def check_fresh(words):
    """Run before playing any future assignment. Never replace colliding rows."""
    ids = valid_ids(words)
    if not ids.isdisjoint(neon_seeds()):
        raise ValueError("Neon development draw reuse")
    check_history(ids)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", type=Path, help="check another draw JSON with a seeds array")
    args = p.parse_args()
    if args.check:
        check_fresh(json.loads(args.check.read_bytes())["seeds"])
        print("No duplicate or overlap with the listed development corpora")
    else:
        known = check_history(valid_ids(neon_seeds()))
        print("Neon draw disjoint from", known, "historical IDs and 33,554,496 Flux draws")
        print(len(records()), "complete shard records match merged CSV")

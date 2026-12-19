#!/usr/bin/env python3
"""Deterministic SHAKE256 seed generator for the 5,000-seed 3-policy paired eval.

Excludes ALL existing development and test seeds across the entire DigKiwi repository.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import secrets
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOMAIN = b"digkiwi-paired-3p-convert-v1/"
TOTAL_SEEDS = 5000
SHARDS = 20
PER_SHARD = TOTAL_SEEDS // SHARDS


def derive_seeds(key_hex: str, count: int = TOTAL_SEEDS) -> list[int]:
    key_bytes = bytes.fromhex(key_hex)
    assert len(key_bytes) == 32, "expected 256-bit key"
    raw = hashlib.shake_256(DOMAIN + key_bytes).digest(8 * count)
    seeds = list(struct.unpack(f"<{count}Q", raw))
    assert len(set(seeds)) == count, "duplicate seed in draw"
    return seeds


def verify_disjoint_from_all_existing(seeds: list[int]) -> dict[str, int]:
    """Verify zero overlap against every historical dev/test seed manifest in DigKiwi."""
    sys.path.insert(0, str(REPO / "research"))
    from paired_diagnostics.corpus import check_fresh  # noqa: E402

    # 1. check_fresh covers: paired_eval (5000), bounded (300+48+64), release_02 (10),
    #    cpu_slack (180), tail_value (480), pivotal (180), and flux (33,554,496).
    check_fresh([str(s) for s in seeds])

    # 2. Also explicitly check newer manifests not yet in corpus.check_fresh.
    seed_set = set(seeds)
    extra_manifests = [
        "research/reach/results/draw.json",
        "research/reach/wide/draw.json",
        "research/ledge/results/draw.json",
        "research/convert/results/draw.json",
    ]
    checked_extra = {}
    for rel in extra_manifests:
        p = REPO / rel
        if p.exists():
            data = json.loads(p.read_bytes())
            existing = {int(x) for x in data["seeds"]}
            overlap = seed_set & existing
            if overlap:
                raise ValueError(f"seed overlap with {rel}: {len(overlap)}")
            checked_extra[rel] = len(existing)
    return checked_extra


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--freeze-commit", required=True)
    p_init.add_argument("--output", type=Path, required=True)

    p_shard = sub.add_parser("shard")
    p_shard.add_argument("--draw", type=Path, required=True)
    p_shard.add_argument("--index", type=int, required=True)

    args = parser.parse_args()
    if args.cmd == "init":
        if args.output.exists():
            raise FileExistsError(f"{args.output} already exists; refusing to overwrite")
        key_hex = secrets.token_hex(32)
        seeds = derive_seeds(key_hex, TOTAL_SEEDS)
        extra_checked = verify_disjoint_from_all_existing(seeds)
        seeds_blob = "".join(f"{s}\n" for s in seeds).encode()
        manifest = {
            "protocol": "digkiwi-paired-3p-convert-v1",
            "freeze_commit": args.freeze_commit,
            "strategies": ["wide_v0", "wide_v2", "convert"],
            "total_seeds": TOTAL_SEEDS,
            "shards": SHARDS,
            "per_shard": PER_SHARD,
            "key": key_hex,
            "seeds_sha256": hashlib.sha256(seeds_blob).hexdigest(),
            "excluded_manifests_verified": {
                "corpus_check_fresh": "paired_eval(5000)+bounded(412)+release_02(10)+cpu_slack(180)+tail_value(480)+pivotal(180)+flux(33554496)",
                **extra_checked,
            },
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(manifest, indent=2) + "\n")
        print(json.dumps(manifest, indent=2))
    elif args.cmd == "shard":
        manifest = json.loads(args.draw.read_text())
        assert manifest["total_seeds"] == TOTAL_SEEDS and manifest["shards"] == SHARDS
        assert 0 <= args.index < SHARDS
        seeds = derive_seeds(manifest["key"], TOTAL_SEEDS)
        seeds_blob = "".join(f"{s}\n" for s in seeds).encode()
        assert hashlib.sha256(seeds_blob).hexdigest() == manifest["seeds_sha256"]
        start = args.index * PER_SHARD
        for s in seeds[start : start + PER_SHARD]:
            print(s)


if __name__ == "__main__":
    main()

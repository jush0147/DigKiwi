#!/usr/bin/env python3
"""Deterministic SHAKE256 seed stream generator for the 5,000-seed 4-policy paired eval.

Modes:
  init --freeze-commit SHA --output research/paired_eval/draw.json
      Generates a fresh 256-bit OS random key via secrets.token_hex(32), verifies
      uniqueness of all 5,000 derived u64 seeds, and writes draw.json.
  shard --draw research/paired_eval/draw.json --index I
      Prints the 250 seeds for shard I (0 <= I < 20) to stdout, one per line.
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

DOMAIN = b"digkiwi-paired-4p-v1/"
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
            raise FileExistsError(f"{args.output} already exists; refusing to overwrite draw")
        key_hex = secrets.token_hex(32)
        seeds = derive_seeds(key_hex, TOTAL_SEEDS)
        seeds_blob = "".join(f"{s}\n" for s in seeds).encode()
        manifest = {
            "protocol": "digkiwi-paired-4p-v1",
            "freeze_commit": args.freeze_commit,
            "strategies": ["flux", "kite", "wide", "pivot"],
            "total_seeds": TOTAL_SEEDS,
            "shards": SHARDS,
            "per_shard": PER_SHARD,
            "key": key_hex,
            "seeds_sha256": hashlib.sha256(seeds_blob).hexdigest(),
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

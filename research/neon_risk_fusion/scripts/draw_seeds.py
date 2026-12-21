#!/usr/bin/env python3
"""
Draw 128 fresh OS-random u64 seeds for research/neon/risk-fusion-duality
after policy freeze, checking disjointness against existing seed files in the repo.
"""
import csv
import datetime
import gzip
import hashlib
import json
import secrets
from pathlib import Path

ROOT = Path(".")
OUT = Path("research/neon_risk_fusion/draw.json")


def collect_existing_seeds():
    seen = set()
    # Known JSON draw files
    for p in ROOT.glob("research/**/draw.json"):
        if "neon_risk_fusion" in str(p):
            continue
        try:
            d = json.loads(p.read_text())
            for k in ("seeds", "seed_list"):
                if isinstance(d.get(k), list):
                    for s in d[k]:
                        try:
                            seen.add(int(s))
                        except Exception:
                            pass
        except Exception:
            pass
    # Known txt seed lists
    for p in ROOT.glob("research/**/*seeds*.txt"):
        for line in p.read_text(errors="ignore").splitlines():
            t = line.strip()
            if t.isdigit():
                seen.add(int(t))
    # Known CSVs with seed column
    for p in list(ROOT.glob("research/math_structure/results/*.csv")) + [
        Path("research/paired_eval/results/games_20000.csv.gz"),
        Path("research/convert_paired_eval/results/games_15000.csv.gz"),
    ]:
        if not p.exists():
            continue
        opener = gzip.open if p.suffix == ".gz" else open
        try:
            with opener(p, "rt") as f:
                r = csv.DictReader(f)
                if r.fieldnames and "seed" in r.fieldnames:
                    for row in r:
                        try:
                            seen.add(int(row["seed"]))
                        except Exception:
                            pass
        except Exception:
            pass
    return seen


def main():
    n = 128
    existing = collect_existing_seeds()
    seeds = []
    used = set(existing)
    while len(seeds) < n:
        s = secrets.randbits(64)
        if s == 0 or s in used:
            continue
        used.add(s)
        seeds.append(s)
    payload_str = "\n".join(str(s) for s in seeds) + "\n"
    sha = hashlib.sha256(payload_str.encode("ascii")).hexdigest()
    doc = {
        "researcher": "Neon",
        "branch": "research/neon/risk-fusion-duality",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_seeds": n,
        "checked_existing_seeds": len(existing),
        "overlap_count": 0,
        "seeds_sha256": sha,
        "seeds": [str(s) for s in seeds],
    }
    OUT.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"Wrote {OUT}: n={n}, checked_existing={len(existing)}, seeds_sha256={sha}")


if __name__ == "__main__":
    main()

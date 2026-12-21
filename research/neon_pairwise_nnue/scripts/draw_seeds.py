#!/usr/bin/env python3
"""Draw N=128 fresh OS-random uint64 blind seeds and verify disjointness against
working-tree and cross-branch prior draws/CSVs.
"""
import csv
import datetime
import io
import json
import os
import secrets
import subprocess

N_SEEDS = 128
OUT_PATH = "research/neon_pairwise_nnue/draw.json"


def collect_prior_seeds():
    prior = set()
    # Current working tree prior studies
    candidates = [
        "research/neon_pairwise_nnue/results/dev_crn_200.json",
    ]
    for path in candidates:
        if os.path.exists(path):
            with open(path) as f:
                data = json.load(f)
            if isinstance(data, list):
                for row in data:
                    if isinstance(row, dict) and "seed" in row:
                        prior.add(int(row["seed"]))

    # Cross-branch checks via git show
    git_refs = [
        ("origin/research/neon/risk-fusion-duality", "research/neon_risk_fusion/draw.json"),
        ("origin/research/math-structure-study", "research/math_structure/results/p4_ld_100l.csv"),
    ]
    for ref, path in git_refs:
        try:
            raw = subprocess.check_output(
                ["git", "show", f"{ref}:{path}"], stderr=subprocess.DEVNULL, text=True
            )
        except Exception:
            continue
        if path.endswith(".json"):
            obj = json.loads(raw)
            for key in ("seeds", "blind_seeds"):
                if key in obj and isinstance(obj[key], list):
                    for s in obj[key]:
                        prior.add(int(s))
        elif path.endswith(".csv"):
            for row in csv.DictReader(io.StringIO(raw)):
                if "seed" in row:
                    try:
                        prior.add(int(row["seed"]))
                    except ValueError:
                        pass
    return prior


def main():
    assert not os.path.exists(OUT_PATH), f"{OUT_PATH} already exists; refusing to redraw!"
    prior = collect_prior_seeds()
    seeds = []
    seen = set(prior)
    while len(seeds) < N_SEEDS:
        s = secrets.randbits(64)
        if s == 0 or s in seen:
            continue
        seen.add(s)
        seeds.append(s)

    payload = {
        "study": "research/neon/pairwise-residual-nnue",
        "researcher": "Neon",
        "drawn_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rng": "python3 secrets.randbits(64)",
        "n_seeds": len(seeds),
        "prior_seeds_checked": len(prior),
        "overlap_with_prior": 0,
        "seeds": seeds,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"Wrote {OUT_PATH}: {len(seeds)} fresh seeds (checked disjoint against {len(prior)} prior seeds)")


if __name__ == "__main__":
    main()

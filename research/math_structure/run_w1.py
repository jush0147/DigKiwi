#!/usr/bin/env python3
"""Run lab/w1 and lab/w1 --maxdigs 161 on data/w1_input.txt, merge with streams.json,
verify hard soundness assertions (LB1 <= actual N, maxdigs(161) <= upper_161),
and write data/w1_bounds.csv and data/w1_summary.json.
"""
import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
W1_BIN = BASE / "lab" / "target" / "release" / "w1"
W1_IN = DATA / "w1_input.txt"


def parse_csv_stdout(text):
    rows = {}
    reader = csv.DictReader(text.strip().splitlines())
    for r in reader:
        rows[r["label"]] = r
    return rows


def main():
    streams = json.loads((DATA / "streams.json").read_text())
    games = streams["games"]
    neon = streams["neon_159"]
    seeds = [s.strip() for s in (DATA / "seeds.txt").read_text().splitlines() if s.strip()]

    # Run W1 bounds (saving witness for the first seed too)
    proc = subprocess.run(
        [str(W1_BIN), "--backtrack", str(W1_IN)],
        check=True,
        capture_output=True,
        text=True,
    )
    (DATA / "w1_witness_example.txt").write_text(proc.stderr)
    w1_rows = parse_csv_stdout(proc.stdout)

    # Run --maxdigs 161
    proc2 = subprocess.run(
        [str(W1_BIN), "--maxdigs", "161", str(W1_IN)],
        check=True,
        capture_output=True,
        text=True,
    )
    md_rows = parse_csv_stdout(proc2.stdout)

    out_rows = []
    lb1_violations = []
    maxdigs_violations = []

    for seed in seeds:
        if seed not in w1_rows or seed not in games:
            continue
        r = w1_rows[seed]
        g = games[seed]
        lb0 = int(r["lb0"])
        lb1 = int(r["lb1"])
        gap = int(r["gap"])
        time_ms = float(r["time_ms"])
        maxdigs_161 = int(md_rows[seed]["maxdigs"])
        upper_161 = g["upper_161_turn0"]
        flux_n = g["flux_N"]
        kite_n = g["kite_N"]
        bc4_n = g["bc4_N"]

        assert lb1 >= lb0, f"{seed}: lb1={lb1} < lb0={lb0}"
        for strat, val in (("flux", flux_n), ("kite", kite_n), ("bc4", bc4_n)):
            if val is not None and lb1 > val:
                lb1_violations.append((seed, strat, lb1, val))
        if upper_161 is not None and maxdigs_161 > upper_161:
            maxdigs_violations.append((seed, maxdigs_161, upper_161))

        out_rows.append({
            "seed": seed,
            "LB0": lb0,
            "LB1": lb1,
            "gap": gap,
            "flux_N": flux_n,
            "kite_N": "" if kite_n is None else kite_n,
            "bc4_N": "" if bc4_n is None else bc4_n,
            "flux_minus_LB1": flux_n - lb1,
            "maxdigs_161": maxdigs_161,
            "upper_161": "" if upper_161 is None else upper_161,
            "upper_minus_maxdigs": "" if upper_161 is None else upper_161 - maxdigs_161,
            "time_ms": round(time_ms, 2),
        })

    # Append neon159
    if neon:
        label = f"neon159_{neon['seed']}"
        r = w1_rows[label]
        lb0, lb1, gap = int(r["lb0"]), int(r["lb1"]), int(r["gap"])
        if lb1 > neon["N"]:
            lb1_violations.append((label, "neon159", lb1, neon["N"]))
        out_rows.append({
            "seed": label,
            "LB0": lb0,
            "LB1": lb1,
            "gap": gap,
            "flux_N": neon["N"],
            "kite_N": "",
            "bc4_N": "",
            "flux_minus_LB1": neon["N"] - lb1,
            "maxdigs_161": int(md_rows[label]["maxdigs"]),
            "upper_161": "",
            "upper_minus_maxdigs": "",
            "time_ms": round(float(r["time_ms"]), 2),
        })

    csv_path = DATA / "w1_bounds.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    assert not lb1_violations, f"LB1 > actual N violations: {lb1_violations}"
    assert not maxdigs_violations, f"maxdigs(161) > upper_161 violations: {maxdigs_violations}"

    s64 = [r for r in out_rows if not r["seed"].startswith("neon159_")]
    gap_hist = dict(sorted(Counter(r["gap"] for r in s64).items()))
    diff_hist = dict(sorted(Counter(r["upper_minus_maxdigs"] for r in s64 if r["upper_minus_maxdigs"] != "").items()))
    summary = {
        "n_seeds": len(s64),
        "lb1_violations": len(lb1_violations),
        "maxdigs_violations": len(maxdigs_violations),
        "LB0_mean": round(sum(r["LB0"] for r in s64) / len(s64), 3),
        "LB0_min_max": [min(r["LB0"] for r in s64), max(r["LB0"] for r in s64)],
        "LB1_mean": round(sum(r["LB1"] for r in s64) / len(s64), 3),
        "LB1_min_max": [min(r["LB1"] for r in s64), max(r["LB1"] for r in s64)],
        "gap_mean": round(sum(r["gap"] for r in s64) / len(s64), 3),
        "gap_hist": gap_hist,
        "flux_minus_LB1_mean": round(sum(r["flux_minus_LB1"] for r in s64) / len(s64), 3),
        "flux_minus_LB1_min_max": [min(r["flux_minus_LB1"] for r in s64), max(r["flux_minus_LB1"] for r in s64)],
        "maxdigs_161_mean": round(sum(r["maxdigs_161"] for r in s64) / len(s64), 3),
        "upper_161_mean": round(sum(r["upper_161"] for r in s64) / len(s64), 3),
        "upper_minus_maxdigs_hist": diff_hist,
        "w1_time_ms_mean": round(sum(r["time_ms"] for r in s64) / len(s64), 2),
        "w1_time_ms_total": round(sum(r["time_ms"] for r in s64), 2),
        "neon_159": out_rows[-1] if neon else None,
    }
    (DATA / "w1_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

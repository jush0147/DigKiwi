"""Reject incomplete panels, choose challengers and write compact interim results."""

import csv
import json
import math
import os
import sys
from pathlib import Path

from frozen import (
    HASHES,
    INDICES,
    MODELS,
    N_SHARDS,
    THRESHOLDS,
    hit,
    inputs,
    promote,
    utility,
)


def check(rows, phase, names):
    seeds = inputs()
    idx = INDICES[phase]
    lookup = {(r["index"], r["model"]): r for r in rows}
    assert len(lookup) == len(rows) == len(names) * len(idx)
    for i in idx:
        group = [lookup[i, m] for m in names]
        assert len({r["opening"] for r in group}) == len({r["cpu"] for r in group}) == 1
        for t in group:
            assert (
                t["cohort"] == phase and t["slot"] == (i - idx.start) % N_SHARDS[phase]
            )
            assert t["seed"] == str(seeds[i]) and t["model_hash"] == HASHES[t["model"]]
            assert (t["cap_status"] == "finish") == hit(t, 161)
            if t["cap_status"] == "excluded":
                assert t["upper"] < 100 - t["dug"]
            assert t["full_us"] > 0 and t["cap_us"] > 0
    for name in names:
        assert len({r["binary"] for r in rows if r["model"] == name}) == 1


def quant(a, q):
    return sorted(a)[math.ceil(q * len(a)) - 1]


def summary(rows):
    f = [r["pieces"] if hit(r, 260) else float("inf") for r in rows]
    h = sum(r["full_us"] for r in rows) / 3.6e9
    c = sum(r["cap_us"] for r in rows) / 3.6e9
    return dict(
        model=rows[0]["model"],
        n=len(rows),
        finished=sum(hit(r, 260) for r in rows),
        best=min(f),
        p01=quant(f, 0.01),
        p05=quant(f, 0.05),
        p10=quant(f, 0.10),
        **{f"le{k}": sum(hit(r, k) for r in rows) for k in THRESHOLDS},
        full_cpu_h=round(h, 5),
        early_cpu_h=round(c, 5),
        excluded=sum(r["cap_status"] == "excluded" for r in rows),
        stop_p50=quant([r["locks"] for r in rows], 0.5),
        stop_p95=quant([r["locks"] for r in rows], 0.95),
        cap_runs_h=round(len(rows) / c, 4),
        tail_points_h=round(sum(map(utility, rows)) / h, 5),
    )


def emit(phase, base, out):
    assert __debug__
    raw = [
        json.loads(t)
        for p in sorted(base.rglob("*.jsonl"))
        for t in p.read_text().splitlines()
    ]
    screen = [t for t in raw if t["cohort"] == "screen"]
    check(screen, "screen", MODELS)
    chosen = promote(screen)
    groups = [("screen", screen, MODELS)]
    if phase == "confirm":
        other = [t for t in raw if t["cohort"] == "confirm"]
        check(other, "confirm", chosen)
        groups.extend([("confirm", other, chosen), ("pooled", screen + other, chosen)])
    assert len(raw) == len(screen) + (len(other) if phase == "confirm" else 0)
    for m in MODELS:
        assert len({r["binary"] for r in raw if r["model"] == m}) == 1
    out.mkdir(exist_ok=True)
    (out / "games.jsonl").write_text(
        "".join(
            json.dumps(t, sort_keys=True) + "\n"
            for t in sorted(raw, key=lambda r: (r["index"], r["model"]))
        )
    )
    (out / "selected.txt").write_text(",".join(chosen) + "\n")
    table = []
    text = [
        "## Paired BC4 tail study",
        "",
        f"Expanded panel includes {', '.join(chosen)}.",
        "",
    ]
    for label, data, names in groups:
        text.extend(
            [
                f"### {label}",
                "",
                "| Model | N | Best | P1 | P5 | ≤161 | ≤167 | ≤170 | ≤175 | ≤180 | 161 attempts/CPU h | Tail points/full CPU h |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for m in names:
            s = summary([r for r in data if r["model"] == m])
            table.append(dict(cohort=label, **s))
            text.append(
                "| "
                + " | ".join(
                    str(s[k])
                    for k in [
                        "model",
                        "n",
                        "best",
                        "p01",
                        "p05",
                        "le161",
                        "le167",
                        "le170",
                        "le175",
                        "le180",
                        "cap_runs_h",
                        "tail_points_h",
                    ]
                )
                + " |"
            )
        text.append("")
    text.append(
        "Tail points count all integer thresholds crossed from 161 through 180. Only actual ≤161 finishes count as target successes. Confirm is the independent 768-seed panel."
    )
    (out / "summary.md").write_text("\n".join(text) + "\n")
    print("\n".join(text))
    with (out / "summary.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            print("models=" + ",".join(chosen), file=f)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print("\n".join(text), file=f)


if __name__ == "__main__":
    emit(sys.argv[1], Path("data"), Path("report"))

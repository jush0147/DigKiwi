#!/usr/bin/env python3
"""Evaluate global fix impact comparing:
  V0: Unpatched (576db441)
  V1: Astra's research/reach/priority.patch
  V2: Complete 0-FP fix (V1 + horizontal-I y=5 fix)
on:
  1. Flux 159 (seed 15818451016100473251, uniform): exact diff of inputs, selected placements, and final score.
  2. Wide 166 (seed 18526576308197504) & Pivot 167 (seed 13435937666463390727).
  3. 40 paired seeds x 4 strategies (flux, kite, wide, pivot) = 160 full games comparing V0 vs V2
     on search quality (mean pieces, divergence count) and CPU cost.
"""
from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")
sys.path.insert(0, str(REPO / "research/paired_eval"))
from generate_seeds import derive_seeds  # noqa: E402


def apply_patch(tree: Path, fix_i_y5: bool) -> None:
    subprocess.run(
        ["patch", "-p1", "-i", str(REPO / "research/reach/priority.patch")],
        cwd=tree,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    if fix_i_y5:
        flux_rs = tree / "blockfish-engine/src/ai/flux.rs"
        old = "above[r] = ((columns * grid) & !((shape.range | collision) as u128)) << 10;"
        new = "above[r] = ((columns * grid) & !(((shape.range & ((1u64 << 50) - 1)) | collision) as u128)) << 10;"
        txt = flux_rs.read_text()
        assert txt.count(old) == 1
        flux_rs.write_text(txt.replace(old, new, 1))


def build_variant(tree: Path) -> tuple[Path, Path]:
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "--locked",
            "-p",
            "blockfish",
            "--features",
            "pivotal-study block-stacker zero-profile",
            "--bin",
            "digkiwi-play",
            "--example",
            "paired_eval_4p",
        ],
        cwd=tree,
        env={**os.environ, "CARGO_TARGET_DIR": str(tree / "target")},
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return (
        tree / "target/release/digkiwi-play",
        tree / "target/release/examples/paired_eval_4p",
    )


def trace_play(binary: Path, seed: str, strategy: str, uniform: bool = False) -> tuple[list[dict], dict]:
    cmd = [str(binary), "--seed", seed, "--strategy", strategy, "--trace"]
    if uniform:
        cmd.append("--uniform")
    lines = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True).splitlines()
    turns = [json.loads(l) for l in lines[:-1]]
    end = json.loads(lines[-1])
    return turns, end


def compare_traces(base_turns: list[dict], alt_turns: list[dict], base_end: dict, alt_end: dict) -> dict:
    first_input_diff = None
    first_place_diff = None
    place_diff_count = 0
    input_diff_count = 0
    for t, (a, b) in enumerate(zip(base_turns, alt_turns)):
        da, db = a["decision"], b["decision"]
        pa = (da["piece"], da["row"], da["column"], da["rotation"])
        pb = (db["piece"], db["row"], db["column"], db["rotation"])
        ia, ib = da["inputs"], db["inputs"]
        if ia != ib:
            input_diff_count += 1
            if first_input_diff is None:
                first_input_diff = {"turn": t, "base_inputs": ia, "alt_inputs": ib, "base_place": pa, "alt_place": pb}
        if pa != pb:
            place_diff_count += 1
            if first_place_diff is None:
                first_place_diff = {"turn": t, "base_place": pa, "alt_place": pb, "base_inputs": ia, "alt_inputs": ib}
    return {
        "base_pieces": base_end["pieces"],
        "alt_pieces": alt_end["pieces"],
        "base_status": base_end["status"],
        "alt_status": alt_end["status"],
        "base_total_keys": sum(len(x["decision"]["inputs"]) for x in base_turns),
        "alt_total_keys": sum(len(x["decision"]["inputs"]) for x in alt_turns),
        "input_diff_turns": input_diff_count,
        "place_diff_turns": place_diff_count,
        "first_input_diff": first_input_diff,
        "first_place_diff": first_place_diff,
    }


def main() -> None:
    play_v0 = REPO / "target/release/digkiwi-play"
    eval_v0 = REPO / "target/release/examples/paired_eval_4p"

    with tempfile.TemporaryDirectory(prefix="reach-global-fix-") as work:
        w = Path(work)
        trees = {}
        bins = {}
        for label, fix_i_y5 in (("v1_astra", False), ("v2_complete", True)):
            t = w / label
            for folder in ("support", "blockfish-engine", "block-stacker", "blockfish-client", "models"):
                shutil.copytree(REPO / folder, t / folder, ignore=shutil.ignore_patterns("target"))
            os.symlink(REPO / "research", t / "research")
            for file in ("Cargo.toml", "Cargo.lock"):
                shutil.copy(REPO / file, t / file)
            apply_patch(t, fix_i_y5)
            trees[label] = t
            bins[label] = build_variant(t)

        # 1. Flux 159, Wide 166, Pivot 167
        special = {}
        for name, seed, strat, unif in [
            ("flux_159", "15818451016100473251", "flux", True),
            ("wide_166", "18526576308197504", "wide", False),
            ("pivot_167", "13435937666463390727", "pivot", False),
        ]:
            t0, e0 = trace_play(play_v0, seed, strat, unif)
            t1, e1 = trace_play(bins["v1_astra"][0], seed, strat, unif)
            t2, e2 = trace_play(bins["v2_complete"][0], seed, strat, unif)
            special[name] = {
                "v0_vs_v1_astra": compare_traces(t0, t1, e0, e1),
                "v0_vs_v2_complete": compare_traces(t0, t2, e0, e2),
                "v1_vs_v2_identical": (t1 == t2 and e1 == e2),
            }

        # 2. 40 paired seeds x 4 strategies: V0 vs V2
        draw = json.loads((REPO / "research/paired_eval/draw.json").read_text())
        seeds40 = derive_seeds(draw["key"], draw["total_seeds"])[:40]
        seed_input = "".join(f"{s}\n" for s in seeds40)

        def run_batch(eval_bin: Path) -> dict[tuple[str, str], dict]:
            lines = subprocess.check_output(
                [str(eval_bin), "--threads", "4"],
                input=seed_input,
                text=True,
                stderr=subprocess.DEVNULL,
            ).splitlines()
            return {(r["seed"], r["strategy"]): r for r in map(json.loads, lines)}

        r0 = run_batch(eval_v0)
        r2 = run_batch(bins["v2_complete"][1])

        paired_40 = {}
        for strat in ("flux", "kite", "wide", "pivot"):
            p0, p2, diffs = [], [], []
            cpu0, cpu2 = [], []
            div_hash = 0
            div_pieces = 0
            for s in map(str, seeds40):
                a, b = r0[(s, strat)], r2[(s, strat)]
                p0.append(a["pieces"])
                p2.append(b["pieces"])
                diffs.append(b["pieces"] - a["pieces"])
                cpu0.append(a["cpu_us"] / 1e6)
                cpu2.append(b["cpu_us"] / 1e6)
                if a["paths_hash"] != b["paths_hash"]:
                    div_hash += 1
                if a["pieces"] != b["pieces"]:
                    div_pieces += 1
            paired_40[strat] = {
                "n": 40,
                "v0_mean_pieces": round(statistics.mean(p0), 3),
                "v2_mean_pieces": round(statistics.mean(p2), 3),
                "mean_diff_v2_minus_v0": round(statistics.mean(diffs), 3),
                "diverged_path_games": div_hash,
                "diverged_piece_games": div_pieces,
                "v0_cpu_s_mean": round(statistics.mean(cpu0), 3),
                "v2_cpu_s_mean": round(statistics.mean(cpu2), 3),
                "cpu_ratio_v2_over_v0": round(sum(cpu2) / sum(cpu0), 4),
            }

        print(json.dumps({"special_cases": special, "paired_40_seeds_v0_vs_v2": paired_40}, indent=2))


if __name__ == "__main__":
    main()

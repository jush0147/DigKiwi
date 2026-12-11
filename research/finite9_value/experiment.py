#!/usr/bin/env python3
"""Fit a BC-4 value correction on legal 9L returns and measure entire games."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import random
from statistics import mean, median
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BIN = ROOT / "target/release/examples/full_cheese"
BASE = ROOT / "models/spatial_bc4.txt"
PLAN = json.loads((HERE / "plan.json").read_text())
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "full_cheese_9l"))
from audit import audit_game
from summarize import group_stats, intervals, objective, paired_stats, first_different_lock, turns_to


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    if path.is_dir():
        return [json.loads(f.read_text()) for f in sorted(path.glob("*.json"))]
    reader = gzip.open if path.suffix == ".gz" else open
    with reader(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def put(path, row):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row, indent=2) + "\n")
    temp.replace(path)


def emit(obj):
    print(json.dumps(obj, indent=2))


def historical_data():
    observed, states, pairs = {}, [], []
    seen = set()
    archive_counts = {}

    def retain(board):
        if not 1 <= board["garbage"] <= 9 or len(board["board_bottom_up"]) >= 20 or board["deadline"].strip():
            return None
        position = (tuple(board["board_bottom_up"]), board["garbage"], board["hold"], board["current_and_next_five"])
        index, _ = observed.setdefault(position, (len(observed), board))
        return index

    def path(src, game, drop_first):
        if game["finish"] != "finished":
            return False
        turns = game["turns"]
        start = turns[0]["before"]
        signature = (src, game.get("suffix_seed"), json.dumps(start, sort_keys=True),
                     tuple(tuple(t["inputs"]) for t in turns))
        if signature in seen:
            return False
        seen.add(signature)
        for index in range(drop_first, len(turns)):
            obs = turns[index]["before"]
            fid = retain(obs)
            if fid is not None:
                states.append((src, fid, obs["garbage"], len(turns) - index))
        return True

    for name in PLAN["trajectory_archives"]:
        entries = load(ROOT / name)
        total_before = (len(seen), len(states), len(pairs))
        for row in entries:
            src = row["task"], row["seed"]
            assert src[0] in {"fresh9", "cap9"}
            if "turns" in row:
                if not row.get("finite9_head") and row.get("arm", "base") == "base":
                    path(src, row, 0)
                continue
            labels = row["labels"]
            if not labels:
                continue
            for label in labels:
                for game in label["rollouts"]:
                    path(src, game, 1)
            # A matched sibling comparison controls the unseen suffix. Compare
            # at the same visible garbage count to preserve the original slope.
            base = labels[0]["rollouts"]
            for label in labels[1:]:
                for left, right in zip(base, label["rollouts"], strict=True):
                    assert left["suffix_seed"] == right["suffix_seed"]
                    if any(f["finish"] != "finished" or len(f["turns"]) < 2 for f in (left, right)):
                        continue
                    a, b = [f["turns"][1]["before"] for f in (left, right)]
                    if a["garbage"] != b["garbage"]:
                        continue
                    ia, ib = retain(a), retain(b)
                    if ia is not None and ib is not None and ia != ib:
                        pairs.append((src, ia, ib, len(right["turns"]) - len(left["turns"])))
        archive_counts[name] = {"sha256": digest(ROOT / name), "episodes": len(seen) - total_before[0],
                                "state_targets": len(states) - total_before[1], "paired_targets": len(pairs) - total_before[2]}
    return list(observed.values()), states, pairs, archive_counts


def held_out(source):
    value = hashlib.sha256(repr((PLAN["fit"]["regression_split_salt"], source)).encode()).digest()
    return value[0] < 51


def per_source_weights(rows):
    counts = Counter(row[0] for row in rows)
    return np.asarray([1 / counts[row[0]] for row in rows], dtype=float)


def centered_states(rows, raw_z, value):
    ids = np.asarray([r[1] for r in rows])
    x = raw_z[ids].copy()
    residual = np.asarray([r[3] for r in rows]) - value[ids]
    weights = per_source_weights(rows)
    by_bucket = defaultdict(list)
    for i, row in enumerate(rows):
        by_bucket[row[0][0], row[2]].append(i)
    for group in by_bucket.values():
        x[group] -= np.average(x[group], axis=0, weights=weights[group])
        residual[group] -= np.average(residual[group], weights=weights[group])
    return x, residual, weights, ids


def matched_pairs(rows, raw_z, value):
    a, b, target = np.asarray([r[1:] for r in rows]).T
    return raw_z[b] - raw_z[a], target - (value[b] - value[a]), per_source_weights(rows), target, value[b] - value[a]


def extract(observed, scratch):
    path = scratch / "observations.jsonl"
    with path.open("w") as file:
        for index, obs in observed:
            print(json.dumps(obs, separators=(",", ":")), file=file)
    output = scratch / "features.jsonl"
    with output.open("w") as out:
        run = subprocess.run([BIN, "--9l-value-features", path], cwd=ROOT, stdout=out, stderr=subprocess.PIPE,
                             text=True, timeout=180, check=False)
    if run.returncode:
        raise RuntimeError(run.stderr)
    rows = load(output)
    assert len(rows) == len(observed)
    return np.asarray([x[0] for x in rows]), np.asarray([x[1] for x in rows])


def write_model(original, name, strength, columns, coef, intercept):
    lines = original.copy()
    bias = float(lines[3])
    dense = lines[5].split()
    for j, delta in zip(columns, coef, strict=True):
        dense[j] = f"{float(dense[j]) + strength * delta:.9g}"
    lines[3] = f"{bias + strength * intercept:.9g}"
    lines[5] = " ".join(dense)
    target = DATA / f"{name}.txt"
    target.write_text("\n".join(lines) + "\n")
    return digest(target)


def fit(scratch):
    assert digest(BASE) == PLAN["baseline_sha256"]
    scratch.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    observed, states, pairs, counts = historical_data()
    base, dense = extract(observed, scratch)
    original = BASE.read_text().splitlines()
    assert original[0].split()[:3] == ["SPATIAL_VAL_V5", "374", "90"]
    columns = PLAN["fit"]["dense_indices"]
    assert set(columns).isdisjoint({0, 1, 2, 20, 21, 22})
    mu = np.asarray(list(map(float, original[1].split())))
    inv = np.asarray(list(map(float, original[2].split())))
    raw_z = ((dense - mu) * inv)[:, columns]
    report = {"archives": counts, "unique_visible_states": len(observed), "folds": {}}
    groups = {}
    for name in ("fit", "diagnostic"):
        test = name == "diagnostic"
        ss = [r for r in states if held_out(r[0]) == test]
        pp = [r for r in pairs if held_out(r[0]) == test]
        groups[name] = centered_states(ss, raw_z, base), matched_pairs(pp, raw_z, base)
        report["folds"][name] = {"sources": len({x[0] for x in ss}), "state_targets": len(ss), "paired_targets": len(pp)}
    (x, y, w, ids), (px, py, pw, _, _) = groups["fit"]
    alpha = PLAN["fit"]["pair_weight"]
    weight = np.r_[w * (1 - alpha) / w.sum(), pw * alpha / pw.sum()]
    a = np.concatenate((x, px))
    scale = np.maximum(np.sqrt(np.average(a * a, axis=0, weights=weight)), 0.25)
    a /= scale
    clip = PLAN["fit"]["clip_residual"]
    target = np.clip(np.r_[y, py], -clip, clip)
    aw = a.T * weight
    coef = np.linalg.solve(aw @ a + PLAN["fit"]["ridge"] * np.eye(len(columns)), aw @ target) / scale
    intercept = -float(np.average(raw_z[ids], axis=0, weights=w) @ coef)
    report["coefficients"] = dict(zip(map(str, columns), coef.tolist()))
    report["intercept"] = intercept
    report["models"] = {}
    strengths = {"base": 0, **PLAN["fit"]["strengths"]}
    for name, strength in strengths.items():
        if name != "base":
            report["models"][name] = write_model(original, name, strength, columns, coef, intercept)
        for fold, ((vx, vy, vw, vi), (qx, qy, qw, actual, old)) in groups.items():
            eval_delta = qx @ coef * strength
            prediction = old + eval_delta
            report["folds"][fold][name] = {
                "within_row_value_mae": float(np.average(abs(vy - vx @ coef * strength), weights=vw)),
                "matched_sibling_mae": float(np.average(abs(qy - eval_delta), weights=qw)),
                "matched_sibling_sign": [int(np.count_nonzero((np.sign(prediction) == np.sign(actual)) & (actual != 0))),
                                         int(np.count_nonzero(actual != 0))],
                "median_absolute_shift": float(np.median(abs((raw_z[vi] @ coef + intercept) * strength))),
            }
    return report


def phase_cases(phase, chosen):
    config = PLAN["phases"][phase]
    seeds = config.get("seeds") or {task: range(start, start + config["n"]) for task,start in config["starts"].items()}
    arms = ("base", *PLAN["fit"]["strengths"]) if phase == "develop" else ("base", chosen)
    assert None not in arms
    return [(task, seed, arm) for task, values in seeds.items() for seed in values for arm in arms]


def play(phase, output, jobs, chosen):
    config = PLAN["phases"][phase]
    cases = phase_cases(phase, chosen)
    random.Random(PLAN["order_seed"]).shuffle(cases)
    output.mkdir(parents=True, exist_ok=True)
    models = {arm: DATA / f"{arm}.txt" for _, _, arm in cases if arm != "base"}
    hashes = {name: digest(path) for name, path in models.items()}
    hashes["base"] = digest(BASE)
    assert hashes["base"] == PLAN["baseline_sha256"]

    def run(case):
        task, seed, arm = case
        out = output / f"{task}_{seed}_{arm}.json"
        if out.exists():
            row = json.loads(out.read_text())
            assert row["model_sha256"] == hashes[arm]
            return
        cpu = config["cpu"]
        args = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", BIN,
                "--value-game", task, str(seed), config["profile"], models.get(arm, arm)]
        result = subprocess.run(args, capture_output=True, cwd=ROOT, text=True, timeout=config["wall"])
        if result.returncode:
            raise RuntimeError(f"{case} exit {result.returncode}: {result.stderr.strip()}")
        row = json.loads(result.stdout)
        assert (row["task"], row["seed"], row["profile"]) == (task, seed, config["profile"])
        audit_game(row)
        row.update(arm=arm, model_sha256=hashes[arm])
        put(out, row)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, _ in enumerate(pool.map(run, cases), 1):
            if i % 8 == 0 or i == len(cases):
                print(f"{phase}: {i}/{len(cases)} complete", flush=True)


def summarize(phase, rows, chosen):
    expected = set(phase_cases(phase, chosen))
    result = {(g["task"], g["seed"], g["arm"]): g for g in rows}
    assert len(rows) == len(result) and result.keys() == expected
    groups = defaultdict(list)
    for (task, seed, arm), row in sorted(result.items()):
        audit_game(row)
        groups[task, arm].append(row)
    report, deltas = {}, defaultdict(list)
    for (task, arm), group in groups.items():
        stats = group_stats(group, 100, task)
        stats["locks"] = sum(len(game["turns"]) for game in group)
        stats["peak_rss_kib_median"] = median(game["peak_rss_kib"] for game in group)
        stats["mlp_evals"] = sum(p["mlp_evals"] for g in group for t in g["turns"]
                                 for profile in t["performance"]["searches"] for p in profile["phases"])
        if arm != "base":
            baseline = groups[task, "base"]
            pairs = list(zip(baseline, group, strict=True))
            for a, b in pairs:
                assert a["seed"] == b["seed"] and a["turns"][0]["before"] == b["turns"][0]["before"]
                assert [t["inputs"] for t in a["roll_in"]] == [t["inputs"] for t in b["roll_in"]]
            delta = [objective(b) - objective(a) for a, b in pairs]
            deltas[arm].append(delta)
            stats["paired"] = paired_stats(delta)
            stats["changed_games"] = sum(first_different_lock(a, b) is not None for a, b in pairs)
            stats["by_seed"] = {a["seed"]: d for (a, _), d in zip(pairs, delta)}
            checkpoints = (9, 25, 50, 75, 91, 100) if task == "100" else (3, 6, 9)
            stats["delta_at_dig_checkpoints"] = {n: mean(turns_to(b, n) - turns_to(a, n) for a,b in pairs)
                                                 for n in checkpoints}
        report.setdefault(task, {})[arm] = stats
    report["pooled"] = {arm: {"mean": mean(map(mean, ds)), "interval_95": intervals(ds)} for arm, ds in deltas.items()}
    return report


def select(report):
    winner = min(PLAN["fit"]["strengths"], key=lambda a: (report["pooled"][a]["mean"], PLAN["fit"]["strengths"][a]))
    return {"arm": winner, "model_sha256": digest(DATA / f"{winner}.txt"),
            "develop_deltas": {a: s["mean"] for a, s in report["pooled"].items()}}


def assess_gate(phase, report, chosen):
    strata = [report[task] for task in ("fresh9", "cap9")]
    deltas = [s[chosen]["paired"]["mean"] for s in strata]
    complete = all(s[chosen]["outcomes"].get("finished", 0) >= s["base"]["outcomes"].get("finished", 0) for s in strata)
    cpu_per_lock = {arm: sum(s[arm]["cpu_seconds"] for s in strata) / sum(s[arm]["locks"] for s in strata)
                    for arm in ("base", chosen)}
    cpu_ratio = cpu_per_lock[chosen] / cpu_per_lock["base"]
    pooled = report["pooled"][chosen]
    if phase == "heldout":
        criteria = {"both_strata": max(deltas) <= -0.125, "aggregate": pooled["mean"] <= -0.25,
                    "paired_interval": pooled["interval_95"][1] < 0, "completion": complete, "cpu": cpu_ratio <= 1.1}
    else:
        criteria = {"both_strata": max(deltas) <= 0, "aggregate": pooled["mean"] < 0, "completion": complete}
    return {"phase": phase, "criteria": criteria, "passed": all(criteria.values()), "cpu_per_lock_ratio": cpu_ratio}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    fit_cli = sub.add_parser("fit")
    fit_cli.add_argument("scratch", type=Path)
    choose_cli = sub.add_parser("select")
    choose_cli.add_argument("summary", type=Path)
    for verb in ("play", "summarize", "gate"):
        p = sub.add_parser(verb)
        p.add_argument("phase", choices=("heldout", "confirm_h10") if verb == "gate" else PLAN["phases"])
        p.add_argument("path", type=Path)
        p.add_argument("--chosen", choices=PLAN["fit"]["strengths"])
        if verb == "play":
            p.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    args = cli.parse_args()
    if args.action == "fit":
        emit(fit(args.scratch))
    elif args.action == "select":
        emit(select(json.loads(args.summary.read_text())))
    elif args.action == "play":
        play(args.phase, args.path, args.jobs, args.chosen)
    elif args.action == "summarize":
        emit(summarize(args.phase, load(args.path), args.chosen))
    else:
        emit(assess_gate(args.phase, json.loads(args.path.read_text()), args.chosen))


if __name__ == "__main__":
    main()

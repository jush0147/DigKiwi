#!/usr/bin/env python3
"""Freeze source-separated context rankers and assess full finite 9L games."""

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
BINARY = ROOT / "target/release/examples/full_cheese"
sys.path.insert(0, str(HERE.parent / "finite9_rank"))
from run import audit_labels, audited_game
from summarize import group_stats, intervals, objective, paired_stats

PLAN = json.loads((HERE / "plan.json").read_text())
ARMS = ("base", "control", "enriched")


def load(path):
    if path.is_dir():
        return [json.loads(p.read_text()) for p in sorted(path.glob("*.json"))]
    read = gzip.open if path.suffix == ".gz" else open
    with read(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def save(path, obj):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(obj, indent=2) + "\n")
    temporary.replace(path)


def call(phase, args):
    budget = PLAN["budget"][phase]
    cpu = budget["cpu"]
    command = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", BINARY, *map(str, args)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=budget["wall"])
    if result.returncode:
        raise RuntimeError(f"{args} exit {result.returncode}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def execute(cases, run, jobs):
    cases = list(cases)
    random.Random(PLAN["order_seed"]).shuffle(cases)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for count, _ in enumerate(pool.map(run, cases), 1):
            if count % 8 == 0 or count == len(cases):
                print(f"{count}/{len(cases)} complete", flush=True)


def contexts(row):
    lo, hi = PLAN["lock_window"]
    task, seed = row["task"], row["seed"]
    found = {}

    def case(world, lock, kind):
        turns = world["baseline"]["turns"]
        if lock > len(turns) or turns[lock - 1]["before"]["garbage"] < PLAN["min_visible"]:
            return None
        return {
            "task": task, "seed": seed, "kind": kind, "lock": lock, "origin_suffix": world["suffix"],
            "observation": turns[lock - 1]["before"], "control_inputs": turns[lock - 1]["inputs"],
            "prefix_inputs": [t["inputs"] for t in turns[:lock - 1]], "teacher_inputs": [],
        }

    def identity(value):
        return json.dumps(value["observation"], sort_keys=True)

    for world in row["discovery"]:
        for arm in ("forced", "free"):
            trace = world[arm]
            mark = trace["first_disagreement"]
            if trace["status"] != "finished" or mark is None or not lo <= mark["lock"] <= hi:
                continue
            record = case(world, mark["lock"], "divergence")
            if record is None:
                continue
            proposed = trace["turns"][mark["lock"] - 1]
            assert record["observation"] == proposed["before"] and record["control_inputs"] == mark["legal_first"]
            existing = found.setdefault(identity(record), record)
            if proposed["inputs"] not in existing["teacher_inputs"]:
                existing["teacher_inputs"].append(proposed["inputs"])
    cases = sorted(found.values(), key=lambda c: c["lock"])[:PLAN["teacher_states_per_source"]]
    controls = [c for lock in range(lo, hi + 1) if (c := case(row["discovery"][0], lock, "control"))
                and identity(c) not in found]
    random.Random(seed ^ PLAN["order_seed"]).shuffle(controls)
    return cases + controls[:PLAN["control_states_per_source"]]


def case_key(row):
    return tuple(row[k] for k in ("task", "seed", "origin_suffix", "lock"))


def case_tag(row):
    return "_".join(map(str, case_key(row)))


def teachers(output, jobs):
    output.mkdir(parents=True, exist_ok=True)
    cases = [(task, seed) for task, seeds in PLAN["diagnostic_seeds"].items() for seed in seeds]

    def run(case):
        task, seed = case
        path = output / f"{task}_{seed}.json"
        if not path.exists():
            row = call("teacher", ["--9l-teacher", task, seed])
            assert (row["task"], row["seed"]) == case
            save(path, row)

    execute(cases, run, jobs)


def audit_context(row, case, worlds):
    assert case_key(row) == case_key(case) and row["observation"] == case["observation"]
    assert [t["inputs"] for t in row["prefix"]] == case["prefix_inputs"]
    audit_labels(row, worlds)
    if row["labels"]:
        assert row["labels"][0]["inputs"] == case["control_inputs"]
        assert all(len(label["future_features"]) == len(row["future_columns"]) for label in row["labels"])
        tails = {f["suffix_seed"] for f in row["labels"][0]["rollouts"]}
        if row["origin_suffix"] is None:
            assert tails == {None}
        else:
            assert row["origin_suffix"] not in tails and None not in tails


def label(group, archive, output, jobs):
    output.mkdir(parents=True, exist_ok=True)
    sources = load(archive)
    if group == "diagnostic":
        expected = {(task, seed) for task, seeds in PLAN["diagnostic_seeds"].items() for seed in seeds}
        assert len(sources) == len(expected) and {(r["task"], r["seed"]) for r in sources} == expected
    else:
        declared = ROOT / PLAN["fit_teacher_archive"]
        assert archive.resolve() == declared.resolve()
    worlds = PLAN[f"{group}_worlds"]
    cases = [case for row in sources for case in contexts(row)]
    assert len({case_key(case) for case in cases}) == len(cases)
    save(output.parent / f"{group}_manifest.json", cases)

    def run(case):
        path = output / f"{case_tag(case)}.json"
        if path.exists():
            row = json.loads(path.read_text())
        else:
            row = call("labels", ["--9l-label-context", *case_key(case), worlds])
        audit_context(row, case, worlds)
        if not path.exists():
            row["kind"] = case["kind"]
            row["teacher_inputs"] = case["teacher_inputs"]
            save(path, row)

    execute(cases, run, jobs)


def labels(row):
    choices = row["labels"]
    vectors = np.asarray([c["features"] + c["future_features"] for c in choices], dtype=float)
    outcomes = np.asarray([c["costs"] for c in choices], dtype=float)
    return vectors - vectors[0], outcomes - outcomes[0]


def fit(rows, use_divergences):
    selected = [r for r in rows if r["labels"] and (use_divergences or r["kind"] == "control")]
    by_source = Counter((r["task"], r["seed"]) for r in selected)
    xs, ys, weight = [], [], []
    for row in selected:
        features, deltas = labels(row)
        risk = deltas.mean(axis=1) + PLAN["loss_tail_weight"] * np.maximum(deltas.max(axis=1) - 1, 0)
        xs.extend(features[1:])
        ys.extend(np.clip(risk[1:], -PLAN["label_clip"], PLAN["label_clip"]))
        weight.extend([1 / (by_source[row["task"], row["seed"]] * (len(features) - 1))] * (len(features) - 1))
    x, by, w = np.asarray(xs), np.asarray(ys), np.asarray(weight)
    scale = np.maximum(np.sqrt(np.average(x * x, axis=0, weights=w)), 0.25)
    x /= scale
    x_weight = x.T * w
    coefficients = np.linalg.solve(x_weight @ x + (PLAN["ridge"] * w.sum()) * np.eye(x.shape[1]), x_weight @ by) / scale
    old = len(selected[0]["columns"])
    return {"columns": selected[0]["columns"], "weights": coefficients[:old].tolist(),
            "future_columns": selected[0]["future_columns"], "future_weights": coefficients[old:].tolist(),
            "lock_window": PLAN["lock_window"], "intervention_margin": PLAN["minimum_predicted_gain"]}


def describe_labels(rows, heads):
    eligible = [r for r in rows if r["labels"]]
    proposal = [r for r in rows if r["kind"] == "divergence"]
    matched = [r for r in proposal if any(a["inputs"] in r["teacher_inputs"] for a in r["labels"][1:])]
    info = {"contexts": len(rows), "eligible": len(eligible), "teacher_contexts": len(proposal),
            "teacher_in_shortlist": len(matched), "cpu_seconds": sum(r["cpu_ticks"] for r in rows) / 100,
            "label_outcomes": dict(Counter(f["finish"] for r in eligible for a in r["labels"] for f in a["rollouts"]))}
    teaching = [float(min(mean(d) for c, d in zip(row["labels"], labels(row)[1])
                          if c["inputs"] in row["teacher_inputs"])) for row in matched]
    info["teacher_positive_zero_negative"] = [sum(d < 0 for d in teaching), sum(d == 0 for d in teaching),
                                               sum(d > 0 for d in teaching)]
    info["teacher_matched_mean_delta"] = mean(teaching) if teaching else None
    if eligible:
        info["hindsight_delta"] = float(mean(min(d.mean() for d in labels(r)[1]) for r in eligible))
    for name, head in heads.items():
        learned = np.asarray(head["weights"] + head["future_weights"])
        outcomes, picked, prediction_error, zero_error = [], 0, [], []
        signed = [0, 0, 0]
        for row in eligible:
            feature, delta = labels(row)
            predicted = feature @ learned
            actual = delta.mean(axis=1)[1:]
            differences = predicted[1:]
            prediction_error.extend(np.abs(actual - differences).tolist())
            zero_error.extend(np.abs(actual).tolist())
            signed[0] += int(np.count_nonzero((np.sign(actual) == np.sign(differences)) & (actual != 0)))
            signed[1] += int(np.count_nonzero(actual > 0))
            signed[2] += int(np.count_nonzero(actual))
            best = int(np.argmin(predicted))
            if predicted[best] < -head["intervention_margin"]:
                picked += 1
                outcomes.append(float(delta[best].mean()))
            else:
                outcomes.append(0.)
        info[name] = {"picked": picked, "mean_delta": mean(outcomes) if outcomes else None,
                      "mean_absolute_error": mean(prediction_error) if prediction_error else None,
                      "zero_delta_error": mean(zero_error) if zero_error else None,
                      "sign_correct_keep_base_comparisons": signed,
                      "wins_ties_losses": [sum(d < 0 for d in outcomes), sum(d == 0 for d in outcomes),
                                           sum(d > 0 for d in outcomes)]}
    return info


def head_path(name):
    return HERE / "data" / f"head_{name}.json"


def load_heads():
    return {name: json.loads(head_path(name).read_text()) for name in ARMS[1:]}


def game_cases():
    plan = PLAN["heldout"]
    return [(task, seed, arm) for task in ("fresh9", "cap9")
            for seed in range(plan[f"{task}_start"], plan[f"{task}_start"] + plan["count"]) for arm in ARMS]


def play(output, jobs):
    output.mkdir(parents=True, exist_ok=True)
    heads = load_heads()
    digests = {name: hashlib.sha256(head_path(name).read_bytes()).hexdigest() for name in heads}

    def run(case):
        task, seed, arm = case
        save_to = output / f"{task}_{seed}_{arm}.json"
        if save_to.exists():
            row = json.loads(save_to.read_text())
        else:
            name = str(head_path(arm).relative_to(ROOT)) if arm in heads else "base"
            row = call("games", ["--rank-play", task, seed, "screen", name])
        assert row["task"] == task and row["seed"] == seed
        audited_game(row)
        lo, hi = PLAN["lock_window"]
        for i, turn in enumerate(row["turns"], 1):
            if "rerank" in turn:
                assert arm in heads and lo <= i <= hi
        if save_to.exists():
            assert row["arm"] == arm and row["head_sha256"] == digests.get(arm)
        else:
            row.update(arm=arm, head_sha256=digests.get(arm))
            save(save_to, row)

    execute(game_cases(), run, jobs)


def summarize(rows):
    cases = {(r["task"], r["seed"], r["arm"]): r for r in rows}
    assert len(rows) == len(cases) and cases.keys() == set(game_cases())
    result, strata = {}, defaultdict(list)
    for task in ("fresh9", "cap9"):
        seeds = sorted({seed for t, seed, _ in cases if t == task})
        groups = {arm: [cases[task, seed, arm] for seed in seeds] for arm in ARMS}
        summary = {arm: group_stats(group, 100, task) for arm, group in groups.items()}
        for a, b in (("base", "control"), ("base", "enriched"), ("control", "enriched")):
            pairs = list(zip(groups[a], groups[b]))
            delta = [objective(right) - objective(left) for left, right in pairs]
            strata[a, b].append(delta)
            first = [next((i for i, (x, y) in enumerate(zip(left["turns"], right["turns"]), 1)
                           if x["inputs"] != y["inputs"]), None) for left, right in pairs]
            for left, right in pairs:
                assert left["turns"][0]["before"] == right["turns"][0]["before"]
            summary[f"{a}_to_{b}"] = {"score": paired_stats(delta), "by_seed": dict(zip(seeds, delta)),
                                      "changed_games": sum(i is not None for i in first),
                                      "cpu_lock_ratio": median((r["cpu_ticks"] / len(r["turns"])) /
                                                               (l["cpu_ticks"] / len(l["turns"])) for l, r in pairs)}
        for arm, group in groups.items():
            turns = [t for g in group for t in g["turns"]]
            rankings = [t["rerank"] for t in turns if "rerank" in t]
            summary[arm]["reranked_locks"] = len(rankings)
            summary[arm]["changed_locks"] = sum(r["chosen_rank"] > 0 for r in rankings)
            summary[arm]["peak_rss_kib_median"] = median(g["peak_rss_kib"] for g in group)
            summary[arm]["mlp_evals"] = sum(p["mlp_evals"] for t in turns for s in t["performance"]["searches"]
                                           for p in s["phases"])
        result[task] = summary
    result["pooled"] = {f"{a}_to_{b}": {"mean": mean(map(mean, ds)), "interval": intervals(ds)}
                        for (a, b), ds in strata.items()}
    return result


def losses(games, output):
    output.mkdir(parents=True, exist_ok=True)
    by_key = {(r["task"], r["seed"], r["arm"]): r for r in games}
    assert by_key.keys() == set(game_cases())
    stats = {}
    for task in ("fresh9", "cap9"):
        pairs = [(g, by_key[task, g["seed"], "enriched"]) for g in games
                 if g["task"] == task and g["arm"] == "base"]
        base, enriched = max(pairs, key=lambda p: (objective(p[1]) - objective(p[0]), -p[0]["seed"]))
        lock, left, right = next((i, a, b) for i, (a, b) in enumerate(zip(base["turns"], enriched["turns"]), 1)
                                 if a["inputs"] != b["inputs"])
        assert left["before"] == right["before"] and right["rerank"]["chosen_rank"] != 0
        case = {"task": task, "seed": base["seed"], "origin_suffix": None, "lock": lock,
                "observation": left["before"], "control_inputs": left["inputs"],
                "prefix_inputs": [t["inputs"] for t in base["turns"][:lock - 1]]}
        row = call("labels", ["--9l-label-context", task, base["seed"], "actual", lock, 1])
        audit_context(row, case, 1)
        alternate = next(label for label in row["labels"][1:] if label["inputs"] == right["inputs"])
        assert row["labels"][0]["costs"][0] + lock - 1 == objective(base)
        row["chosen_inputs"] = right["inputs"]
        save(output / f"{task}.json", row)
        stats[task] = {"seed": base["seed"], "lock": lock, "base": objective(base),
                       "only_first_change": alternate["costs"][0] + lock - 1,
                       "full_enriched": objective(enriched), "cpu_seconds": row["cpu_ticks"] / 100}
    return stats


def print_json(data):
    print(json.dumps(data, indent=2))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    label_cli = sub.add_parser("label")
    label_cli.add_argument("group", choices=("fit", "diagnostic"))
    label_cli.add_argument("source", type=Path)
    label_cli.add_argument("output", type=Path)
    label_cli.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    loss_cli = sub.add_parser("losses")
    loss_cli.add_argument("path", type=Path)
    loss_cli.add_argument("output", type=Path)
    for action in ("fit", "teacher", "diagnostic", "play", "summarize"):
        parser = sub.add_parser(action)
        parser.add_argument("path", type=Path)
        if action in {"play", "teacher"}:
            parser.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    args = cli.parse_args()
    if args.command == "label":
        label(args.group, args.source, args.output, args.jobs)
    elif args.command == "teacher":
        teachers(args.path, args.jobs)
    elif args.command == "fit":
        rows = load(args.path)
        archive_sources = {(r["task"], r["seed"]) for r in load(ROOT / PLAN["fit_teacher_archive"])}
        assert {(r["task"], r["seed"]) for r in rows} == archive_sources
        heads = {name: fit(rows, name == "enriched") for name in ARMS[1:]}
        for name, head in heads.items():
            head_path(name).parent.mkdir(parents=True, exist_ok=True)
            save(head_path(name), head)
        print_json(describe_labels(rows, heads))
    elif args.command == "diagnostic":
        rows, heads = load(args.path), load_heads()
        report = describe_labels(rows, heads)
        report["by_kind"] = {kind: describe_labels([r for r in rows if r["kind"] == kind], heads)
                             for kind in ("control", "divergence")}
        print_json(report)
    elif args.command == "play":
        play(args.path, args.jobs)
    elif args.command == "losses":
        print_json(losses(load(args.path), args.output))
    else:
        print_json(summarize(load(args.path)))


if __name__ == "__main__":
    main()

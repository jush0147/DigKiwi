#!/usr/bin/env python3
"""Freeze one complete-9L counterfactual per source, then test fresh continuations."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from math import comb
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "finite9_divergence"))
from experiment import audit_context, contexts, load, save

PLAN = json.loads((HERE / "plan.json").read_text())
BINARY = ROOT / "target/release/examples/full_cheese"
OFFSETS = tuple(range(PLAN["validation_offset"], PLAN["validation_offset"] + PLAN["validation_worlds"],
                      PLAN["batch_worlds"]))
CONFIRMATION_OFFSETS = tuple(PLAN["confirmation_offset"] + offset - PLAN["validation_offset"] for offset in OFFSETS)


def print_json(value):
    print(json.dumps(value, indent=2))


def source(row):
    return row["task"], row["seed"]


def run_binary(phase, *args):
    budget = PLAN["budget"][phase]
    cpu = budget["cpu"]
    cmd = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", BINARY, *map(str, args)]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=budget["wall"])
    if run.returncode:
        raise RuntimeError(f"{args} failed with {run.returncode}: {run.stderr.strip()}")
    return json.loads(run.stdout)


def execute(items, work, jobs):
    items = list(items)
    random.Random(PLAN["order_seed"]).shuffle(items)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for count, _ in enumerate(pool.map(work, items), 1):
            if count % 4 == 0 or count == len(items):
                print(f"{count}/{len(items)} complete", flush=True)


def novel_sources():
    return {(task, seed) for task, seeds in PLAN["new_seeds"].items() for seed in seeds}


def teacher(output, jobs):
    output.mkdir(parents=True, exist_ok=True)

    def work(case):
        task, seed = case
        path = output / f"{task}_{seed}.json"
        if not path.exists():
            row = run_binary("teacher", "--9l-teacher", task, seed)
            assert source(row) == case
            save(path, row)

    execute(sorted(novel_sources()), work, jobs)


def new_checkpoint(teacher_row):
    task, seed = source(teacher_row)
    lo, hi = PLAN["lock_window"]
    possible = []
    for i, world in enumerate(teacher_row["discovery"]):
        for kind in ("forced", "free"):
            witness = world[kind]
            mark = witness["first_disagreement"]
            if witness["status"] != "finished" or mark is None or not lo <= mark["lock"] <= hi:
                continue
            lock = mark["lock"]
            base = world["baseline"]["turns"]
            if lock > len(base) or base[lock - 1]["before"]["garbage"] < PLAN["min_visible"]:
                continue
            choice = witness["turns"][lock - 1]
            assert choice["before"] == base[lock - 1]["before"]
            assert mark["legal_first"] == base[lock - 1]["inputs"]
            case = {"task": task, "seed": seed, "origin_suffix": world["suffix"], "lock": lock,
                    "observation": choice["before"], "control_inputs": base[lock - 1]["inputs"],
                    "prefix_inputs": [t["inputs"] for t in base[:lock - 1]],
                    "kind": "divergence", "teacher_inputs": [choice["inputs"]], "teacher_rank": mark["final_rank"]}
            possible.append(((mark["final_rank"] not in (2, 3), lock, i, kind), case))
    if possible:
        return min(possible, key=lambda item: item[0])[1]
    return next((c for c in contexts(teacher_row) if c["kind"] == "control"), None)


def screen(teachers, output, jobs):
    output.mkdir(parents=True, exist_ok=True)
    rows = load(teachers)
    assert len(rows) == len(novel_sources()) and {source(r) for r in rows} == novel_sources()
    manifest = [new_checkpoint(r) for r in rows]
    assert all(c is not None for c in manifest), "a planned source has no eligible checkpoint"
    save(output.parent / "screen_manifest.json", manifest)

    def work(case):
        task, seed = source(case)
        output_path = output / f"{task}_{seed}.json"
        if output_path.exists():
            row = json.loads(output_path.read_text())
        else:
            row = run_binary("screen", "--9l-label-context", task, seed, case["origin_suffix"], case["lock"],
                             PLAN["screen_worlds"])
        audit_context(row, case, PLAN["screen_worlds"])
        row.update(kind=case["kind"], teacher_inputs=case["teacher_inputs"], teacher_rank=case.get("teacher_rank"))
        save(output_path, row)

    execute(manifest, work, jobs)


def difference(baseline, alternate):
    return [v - b for b, v in zip(baseline["costs"], alternate["costs"], strict=True)]


def select(rows, cohort):
    groups = defaultdict(list)
    for row in rows:
        groups[source(row)].append(row)
    candidates = []
    for (task, seed), contexts_for_source in sorted(groups.items()):
        ranked = []
        for row in contexts_for_source:
            for rank, alternate in enumerate(row["labels"][1:], 1):
                delta = difference(row["labels"][0], alternate)
                ranked.append(((mean(delta), row["lock"], rank, row["origin_suffix"]), row, rank, delta))
        if not ranked:
            candidates.append({"cohort": cohort, "task": task, "seed": seed, "eligible": False})
            continue
        _, row, rank, delta = min(ranked, key=lambda item: item[0])
        baseline, alternate = row["labels"][0], row["labels"][rank]
        candidates.append({
            "cohort": cohort, "task": task, "seed": seed, "eligible": True,
            "kind": row["kind"], "observation": row["observation"], "origin_suffix": row["origin_suffix"],
            "lock": row["lock"], "rank": rank, "prefix_inputs": [t["inputs"] for t in row["prefix"]],
            "control_inputs": baseline["inputs"], "alternate_inputs": alternate["inputs"],
            "teacher_supported": alternate["inputs"] in row["teacher_inputs"],
            "screen_suffixes": [r["suffix_seed"] for r in baseline["rollouts"]], "screen_deltas": delta,
            "passes_screen": mean(delta) <= -PLAN["minimum_screen_gain"],
        })
    return candidates


def freeze(screened, path):
    old = load(ROOT / PLAN["replication_archive"])
    new = load(screened)
    earlier = {source(row) for row in old}
    assert earlier.isdisjoint(novel_sources()) and len(earlier) == 8
    assert {source(row) for row in new} == novel_sources() and len(new) == len(novel_sources())
    manifest = select(old, "replication") + select(new, "novel")
    if path.exists():
        assert json.loads(path.read_text()) == manifest
    else:
        save(path, manifest)
    return manifest


def verify_batch(row, case, offset, sha):
    audit_context(row, case, PLAN["batch_worlds"])
    assert row["world_offset"] == offset and row["validation_rank"] == case["rank"]
    assert len(row["labels"]) == 2 and row["labels"][1]["inputs"] == case["alternate_inputs"]
    assert row["selection_sha256"] == sha and row["cohort"] == case["cohort"]
    for label in row["labels"]:
        suffixes = {f["suffix_seed"] for f in label["rollouts"]}
        assert suffixes.isdisjoint(case["screen_suffixes"])


def validate(frozen, output, jobs, offsets=OFFSETS):
    inputs = frozen.read_bytes()
    sha = hashlib.sha256(inputs).hexdigest()
    manifest = json.loads(inputs)
    output.mkdir(parents=True, exist_ok=True)
    cases = [(case, offset) for case in manifest for offset in offsets if case["eligible"]]

    def work(item):
        case, offset = item
        task, seed = source(case)
        path = output / f"{task}_{seed}_{offset}.json"
        if path.exists():
            row = json.loads(path.read_text())
        else:
            row = run_binary("validation", "--9l-label-context", task, seed, case["origin_suffix"], case["lock"],
                             PLAN["batch_worlds"], case["rank"], offset)
            row.update(selection_sha256=sha, cohort=case["cohort"])
        verify_batch(row, case, offset, sha)
        if not path.exists():
            save(path, row)

    execute(cases, work, jobs)


def bootstrap(values, seed):
    rng = random.Random(seed)
    n = len(values)
    draws = sorted(mean(rng.choices(values, k=n)) for _ in range(10000))
    return [draws[250], draws[9749]]


def two_level_bootstrap(cases, seed):
    rng = random.Random(seed)
    n = len(cases)
    sampled = sorted(mean(mean(rng.choices(values, k=len(values))) for values in rng.choices(cases, k=n))
                     for _ in range(10000))
    return [sampled[250], sampled[9749]]


def risk_upper(count, n):
    if count == n:
        return 1.0
    low, high = 0., 1.
    for _ in range(45):
        guess = (low + high) / 2
        chance = sum(comb(n, j) * guess**j * (1 - guess)**(n - j) for j in range(count + 1))
        if chance > PLAN["alpha"]:
            low = guess
        else:
            high = guess
    return (low + high) / 2


def holm(rows):
    ordered = sorted(rows, key=lambda r: r["sign_p"])
    running = 0.0
    for i, row in enumerate(ordered):
        running = max(running, (len(rows) - i) * row["sign_p"])
        row["holm_sign_p"] = min(1.0, running)


def resplit(rows):
    diagnostic = {}
    for size in PLAN["exploratory_resplit_sizes"]:
        passed, other = [], []
        for row in rows:
            values = row["validation_deltas"]
            rng = random.Random(row["seed"] ^ size ^ PLAN["order_seed"])
            total = sum(values)
            for _ in range(PLAN["exploratory_resplit_repetitions"]):
                screen = sum(rng.sample(values, size))
                if screen / size <= -PLAN["minimum_screen_gain"]:
                    passed.append(screen / size)
                    other.append((total - screen) / (len(values) - size))
        diagnostic[size] = {
            "repeated_partitions": len(rows) * PLAN["exploratory_resplit_repetitions"],
            "passing_partitions": len(passed),
            "screen_mean": mean(passed) if passed else None,
            "complement_mean": mean(other) if other else None,
            "complement_keeps_half_piece_share":
                mean(x <= -PLAN["minimum_validation_gain"] for x in other) if other else None,
        }
    return diagnostic


def meets_validation(mean_delta, interval, finishes, adverse):
    return (mean_delta <= -PLAN["minimum_validation_gain"] and interval[1] < 0
            and finishes[1] >= finishes[0] and adverse <= PLAN["max_adverse_worlds"])


def summarize(frozen, raw, offsets=OFFSETS):
    inputs = frozen.read_bytes()
    sha = hashlib.sha256(inputs).hexdigest()
    manifest = json.loads(inputs)
    indexed = {(*source(row), row["world_offset"]): row for row in raw}
    expected = {(*source(case), j) for case in manifest if case["eligible"] for j in offsets}
    assert len(indexed) == len(raw) and indexed.keys() == expected
    results = []
    for case in manifest:
        if not case["eligible"]:
            continue
        task, seed = source(case)
        rows = [indexed[task, seed, offset] for offset in offsets]
        for row, offset in zip(rows, offsets, strict=True):
            verify_batch(row, case, offset, sha)
        used = [f["suffix_seed"] for row in rows for f in row["labels"][0]["rollouts"]]
        assert len(used) == len(set(used)) == PLAN["validation_worlds"]
        delta = [d for row in rows for d in difference(*row["labels"])]
        finishes = [sum(f["finish"] == "finished" for row in rows for f in row["labels"][i]["rollouts"])
                    for i in (0, 1)]
        win, tie, loss = (sum(predicate(d) for d in delta) for predicate in (lambda x: x < 0, lambda x: x == 0, lambda x: x > 0))
        p = sum(comb(win + loss, i) for i in range(win, win + loss + 1)) / 2 ** (win + loss)
        interval = bootstrap(delta, seed)
        adverse = sum(d >= PLAN["adverse_pieces"] for d in delta)
        conditional_pass = meets_validation(mean(delta), interval, finishes, adverse)
        results.append({
            **{k: case[k] for k in ("cohort", "task", "seed", "lock", "rank", "kind", "teacher_supported", "passes_screen")},
            "screen_deltas": case["screen_deltas"], "validation_deltas": delta,
            "screen_mean": mean(case["screen_deltas"]), "validation_mean": mean(delta), "paired_mean_95": interval,
            "wins_ties_losses": [win, tie, loss], "large_losses": adverse,
            "large_loss_probability_upper_95": risk_upper(adverse, len(delta)),
            "sign_p": p, "finished": finishes, "passes_validation_conditions": conditional_pass,
            "supported": conditional_pass and (offsets == CONFIRMATION_OFFSETS or case["passes_screen"]),
            "cpu_seconds": sum(row["cpu_ticks"] for row in rows) / 100,
        })
    holm(results)
    output = {"selection_sha256": sha, "world_offsets": offsets,
              "sources_without_candidate": [source(c) for c in manifest if not c["eligible"]], "by_source": results}
    if offsets == CONFIRMATION_OFFSETS:
        return output
    output["exploratory_resplit"] = resplit(results)
    for population in ("replication", "novel"):
        cohort = [r for r in results if r["cohort"] == population]
        chosen = [r for r in cohort if r["passes_screen"]]
        output[population] = {"sources": len(cohort), "passing_screen": len(chosen),
                              "passing_validation": sum(r["supported"] for r in chosen),
                              "all_screen_mean": mean(r["screen_mean"] for r in cohort) if cohort else None,
                              "all_validation_mean": mean(r["validation_mean"] for r in cohort) if cohort else None,
                              "screened_mean": mean(r["screen_mean"] for r in chosen) if chosen else None,
                              "screened_validation_mean": mean(r["validation_mean"] for r in chosen) if chosen else None,
                              "screened_validation_95": two_level_bootstrap([r["validation_deltas"] for r in chosen], 82304)
                              if chosen else None,
                              "validation_worlds": sum(len(r["validation_deltas"]) for r in cohort),
                              "outcomes": dict(Counter("win" if d < 0 else "loss" if d > 0 else "tie"
                                                       for r in chosen for d in r["validation_deltas"])),
                              "cpu_seconds": sum(r["cpu_seconds"] for r in cohort)}
    return output


def freeze_confirmation(primary, results, output):
    data = primary.read_bytes()
    assert results["selection_sha256"] == hashlib.sha256(data).hexdigest()
    assert tuple(results["world_offsets"]) == OFFSETS
    cases = {source(x): x for x in json.loads(data)}
    chosen = []
    for task in PLAN["new_seeds"]:
        possible = [r for r in results["by_source"] if r["task"] == task and r["passes_validation_conditions"]]
        if possible:
            first = min(possible, key=lambda r: (r["validation_mean"], r["seed"]))
            chosen.append({**cases[source(first)], "primary_validation_mean": first["validation_mean"]})
    if output.exists():
        assert json.loads(output.read_text()) == chosen
    else:
        save(output, chosen)
    return chosen


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for command in ("teacher", "screen", "validate", "freeze", "summarize"):
        parser = sub.add_parser(command)
        parser.add_argument("path", type=Path)
        if command != "teacher":
            parser.add_argument("second", type=Path)
        if command in {"teacher", "screen", "validate"}:
            parser.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
        if command in {"validate", "summarize"}:
            parser.add_argument("--confirmation", action="store_true")
    confirm = sub.add_parser("freeze-confirmation")
    confirm.add_argument("primary", type=Path)
    confirm.add_argument("results", type=Path)
    confirm.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.command == "teacher":
        teacher(args.path, args.jobs)
    elif args.command == "screen":
        screen(args.path, args.second, args.jobs)
    elif args.command == "freeze":
        print_json(freeze(args.path, args.second))
    elif args.command == "freeze-confirmation":
        print_json(freeze_confirmation(args.primary, json.loads(args.results.read_text()), args.output))
    elif args.command == "validate":
        validate(args.path, args.second, args.jobs, CONFIRMATION_OFFSETS if args.confirmation else OFFSETS)
    else:
        print_json(summarize(args.path, load(args.second), CONFIRMATION_OFFSETS if args.confirmation else OFFSETS))


if __name__ == "__main__":
    main()

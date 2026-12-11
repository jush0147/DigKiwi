#!/usr/bin/env python3
"""Compare legal candidate sources and nested screening budgets for complete 9L."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "finite9_stability"))
from study import bootstrap, load, risk_upper, save, two_level_bootstrap
from audit import audit_game
from run import trajectory_queue

PLAN = json.loads((HERE / "plan.json").read_text())
BINARY = ROOT / "target/release/examples/full_cheese"
TASKS = tuple(PLAN["seeds"])
TEST_N = sum(n for _, n in PLAN["test_chunks"])
EXPECTED = {(task, seed) for task, seeds in PLAN["seeds"].items() for seed in seeds}


def key(row):
    return row["task"], row["seed"]


def tag(row):
    return "_".join(map(str, key(row)))


def emit(obj):
    print(json.dumps(obj, indent=2))


def call(phase, args):
    budget = PLAN["budgets"][phase]
    cpu = budget["cpu"]
    cmd = ["prlimit", f"--cpu={cpu}:{cpu + 5}", "--", BINARY, *map(str, args)]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=budget["wall"])
    if result.returncode:
        raise RuntimeError(f"{args} failed ({result.returncode}): {result.stderr.strip()}")
    return json.loads(result.stdout)


def execute(work, tasks, jobs):
    tasks = list(tasks)
    random.Random(PLAN["order_seed"]).shuffle(tasks)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for count, _ in enumerate(pool.map(work, tasks), 1):
            if count % 8 == 0 or count == len(tasks):
                print(f"{count}/{len(tasks)} complete", flush=True)


def proposals(output, jobs):
    output.mkdir(parents=True, exist_ok=True)

    def work(case):
        task, seed = case
        path = output / f"{task}_{seed}.json"
        if not path.exists():
            row = call("propose", ["--9l-propose", task, seed])
            assert key(row) == case
            save(path, row)

    execute(work, sorted(EXPECTED), jobs)


def validate_sources(rows, whole=True):
    keys = {key(r) for r in rows}
    assert len(rows) == len(keys) and keys <= EXPECTED
    if whole:
        assert keys == EXPECTED
    for row in rows:
        anchor = row["anchor"]
        if anchor is None:
            continue
        assert key(anchor) == key(row) and 2 <= anchor["lock"] <= 6
        assert anchor["observation"]["garbage"] >= 5
        assert 2 <= len(anchor["proposals"]) <= 3
        assert anchor["proposals"][0]["roles"] == ["baseline"]
        assert len({tuple(p["inputs"]) for p in anchor["proposals"]}) == len(anchor["proposals"])


def audit(row, anchor, offset, worlds):
    assert key(row) == key(anchor) and row["offset"] == offset
    assert row["lock"] == anchor["lock"] and row["observation"] == anchor["observation"]
    assert [t["inputs"] for t in row["prefix"]] == anchor["prefix_inputs"]
    matched = [{} for _ in range(worlds)]
    suffixes = [f["suffix_seed"] for f in row["labels"][0]["rollouts"]]
    assert len(suffixes) == len(set(suffixes)) == worlds and None not in suffixes
    for label, proposal in zip(row["labels"], anchor["proposals"], strict=True):
        assert label["inputs"] == proposal["inputs"] and label["roles"] == proposal["roles"]
        for i, (cost, fork) in enumerate(zip(label["costs"], label["rollouts"], strict=True)):
            assert fork["suffix_seed"] == suffixes[i]
            assert fork["turns"][0]["before"] == anchor["observation"]
            assert fork["turns"][0]["inputs"] == proposal["inputs"]
            assert cost == (len(fork["turns"]) if fork["finish"] == "finished" else 46)
            turns = row["prefix"] + fork["turns"]
            audit_game({"task": row["task"], "roll_in": row["roll_in"], "turns": turns,
                        "dug": sum(t["dug"] for t in turns), "cap": len(row["prefix"]) + 45,
                        "finish": fork["finish"]})
            for pos, piece in trajectory_queue(row["roll_in"] + turns).items():
                assert matched[i].setdefault(pos, piece) == piece


def batches(sources, output, phase, jobs, sha=None):
    validate_sources(sources, whole=phase != "confirm")
    output.mkdir(parents=True, exist_ok=True)
    anchors = output.parent / ("confirm_anchors" if phase == "confirm" else "anchors")
    anchors.mkdir(exist_ok=True)
    chunks = PLAN[f"{phase}_chunks"]
    requests = []
    for row in sources:
        anchor = row["anchor"]
        if anchor is None:
            continue
        path = anchors / f"{tag(row)}.json"
        save(path, anchor)
        requests.extend((anchor, path, offset, count) for offset, count in chunks)

    def work(job):
        anchor, path, offset, count = job
        dest = output / f"{tag(anchor)}_{offset}.json"
        if dest.exists():
            row = json.loads(dest.read_text())
        else:
            row = call(phase, ["--9l-proposal-batch", path, offset, count])
            row["frozen_sha256"] = sha
        assert row["frozen_sha256"] == sha
        audit(row, anchor, offset, count)
        if not dest.exists():
            save(dest, row)

    execute(work, requests, jobs)


def indexed(raw, sources, phase):
    by_key = {(*key(r), r["offset"]): r for r in raw}
    expected = {(*key(r), offset) for r in sources if r["anchor"] is not None for offset, _ in PLAN[f"{phase}_chunks"]}
    assert len(by_key) == len(raw) and by_key.keys() == expected
    return by_key


def combine(by_key, anchor, phase):
    costs = [[] for _ in anchor["proposals"]]
    finishes = [0] * len(costs)
    suffixes, cpu = [], 0
    for offset, count in PLAN[f"{phase}_chunks"]:
        row = by_key[*key(anchor), offset]
        audit(row, anchor, offset, count)
        suffixes.extend(f["suffix_seed"] for f in row["labels"][0]["rollouts"])
        cpu += row["cpu_ticks"]
        for i, label in enumerate(row["labels"]):
            costs[i].extend(label["costs"])
            finishes[i] += sum(f["finish"] == "finished" for f in label["rollouts"])
    assert len(set(suffixes)) == len(suffixes)
    deltas = [[v - b for b, v in zip(costs[0], proposed, strict=True)] for proposed in costs]
    return {"deltas": deltas, "suffixes": suffixes, "cpu_seconds": cpu / 100, "finishes": finishes}


def choose(deltas, n):
    score, candidate = min((mean(d[:n]), i) for i, d in enumerate(deltas[1:], 1))
    return candidate if score <= -PLAN["selection_minimum_gain"] else 0


def candidate_stats(roles, delta, finish, seed, index):
    val = mean(delta)
    interval = bootstrap(delta, seed ^ index)
    large_losses = sum(d >= PLAN["large_loss_pieces"] for d in delta)
    return {"index": index, "roles": roles, "test_deltas": delta, "mean_test_delta": val,
            "interval_95": interval, "large_losses": large_losses,
            "large_loss_upper_95": risk_upper(large_losses, len(delta)), "finished": finish,
            "supported": val <= -PLAN["independent_minimum_gain"] and interval[1] < 0
            and finish[1] >= finish[0] and large_losses <= PLAN["maximum_large_losses"]}


def freeze(sources, screened, output):
    validate_sources(sources)
    by_key = indexed(screened, sources, "screen")
    frozen = []
    for row in sorted(sources, key=key):
        anchor = row["anchor"]
        if anchor is None:
            frozen.append({**row, "screen": None, "selected": {str(n): 0 for n in PLAN["screen_window_sizes"]}})
            continue
        evaluated = combine(by_key, anchor, "screen")
        frozen.append({**row, "screen": evaluated, "selected": {str(n): choose(evaluated["deltas"], n)
                                                               for n in PLAN["screen_window_sizes"]}})
    if output.exists():
        assert json.loads(output.read_text()) == frozen
    else:
        save(output, frozen)
    return {"sources": len(frozen), "anchors": sum(x["anchor"] is not None for x in frozen),
            "selected": {str(n): sum(x["selected"][str(n)] != 0 for x in frozen) for n in PLAN["screen_window_sizes"]},
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}


def summarize(frozen, tested):
    sha = hashlib.sha256(frozen.read_bytes()).hexdigest()
    sources = json.loads(frozen.read_bytes())
    validate_sources(sources)
    assert all(r["frozen_sha256"] == sha for r in tested)
    by_key = indexed(tested, sources, "test")
    rows = []
    for row in sources:
        entry = {"task": row["task"], "seed": row["seed"], "selected": row["selected"], "candidates": [],
                 "policy_deltas": {str(n): [0] * TEST_N for n in PLAN["screen_window_sizes"]},
                 "test_cpu_seconds": 0}
        anchor = row["anchor"]
        if anchor is None:
            rows.append(entry)
            continue
        entry["lock"] = anchor["lock"]
        result = combine(by_key, anchor, "test")
        assert set(row["screen"]["suffixes"]).isdisjoint(result["suffixes"])
        assert row["selected"] == {str(n): choose(row["screen"]["deltas"], n) for n in PLAN["screen_window_sizes"]}
        entry["test_cpu_seconds"] = result["cpu_seconds"]
        for i, p in enumerate(anchor["proposals"][1:], 1):
            finish = [result["finishes"][j] for j in (0, i)]
            stats = candidate_stats(p["roles"], result["deltas"][i], finish, row["seed"], i)
            stats["screen_mean"] = {str(n): mean(row["screen"]["deltas"][i][:n]) for n in PLAN["screen_window_sizes"]}
            entry["candidates"].append(stats)
        entry["policy_deltas"] = {n: result["deltas"][index] for n, index in row["selected"].items()}
        entry["policy_screen_mean"] = {n: mean(row["screen"]["deltas"][index][:int(n)]) for n,index in row["selected"].items()}
        rows.append(entry)
    return {"frozen_sha256": sha, "test_cpu_seconds": sum(r["test_cpu_seconds"] for r in rows),
            "overall": describe(rows), "by_task": {task: describe([r for r in rows if r["task"] == task]) for task in TASKS},
            "by_seed": rows}


def describe(rows):
    both_distinct = []
    roles = defaultdict(list)
    candidates = [c for r in rows for c in r["candidates"]]
    for row in rows:
        possible = {}
        for proposal in row["candidates"]:
            for role in proposal["roles"]:
                roles[role].append(proposal)
                possible[role] = proposal
        if "h10" in possible and "native" in possible and possible["h10"]["index"] != possible["native"]["index"]:
            both_distinct.append([a - b for a, b in zip(possible["h10"]["test_deltas"], possible["native"]["test_deltas"], strict=True)])
    info = {"sources": len(rows), "anchors": sum(bool(r["candidates"]) for r in rows),
            "all_candidates": len(candidates), "supported_candidates": sum(c["supported"] for c in candidates),
            "families": {role: {"proposals": len(values), "mean_test_delta": mean(x["mean_test_delta"] for x in values),
                                   "supported": sum(x["supported"] for x in values)} for role, values in sorted(roles.items())},
            "distinct_h10_vs_native": {"sources": len(both_distinct),
                                       "delta": mean(map(mean, both_distinct)) if both_distinct else None}}
    for size in PLAN["screen_window_sizes"]:
        size = str(size)
        selected = [r for r in rows if r["selected"][size]]
        sets = [r["policy_deltas"][size] for r in rows]
        alternatives = [next(c for c in r["candidates"] if c["index"] == r["selected"][size]) for r in selected]
        info[size] = {"selected": len(selected), "supported": sum(c["supported"] for c in alternatives),
                      "candidate_forecast_mae": mean(abs(c["screen_mean"][size] - c["mean_test_delta"]) for c in candidates)
                      if candidates else None,
                      "mean_conditional_delta_selected": mean(c["mean_test_delta"] for c in alternatives) if alternatives else None,
                      "screen_mean_selected": mean(r["policy_screen_mean"][size] for r in selected) if selected else None,
                      "mean_policy_delta": mean(map(mean, sets)), "policy_interval_95": two_level_bootstrap(sets, 831729),
                      "large_losses": sum(c["large_losses"] for c in alternatives),
                      "selected_worlds": len(selected) * TEST_N,
                      "selected_outcomes": dict(Counter("win" if d < 0 else "loss" if d > 0 else "tie"
                                                         for c in alternatives for d in c["test_deltas"]))}
    a, b = map(str, PLAN["screen_window_sizes"])
    diff = [[y - x for x, y in zip(r["policy_deltas"][a], r["policy_deltas"][b], strict=True)] for r in rows]
    info["twelve_minus_four"] = {"mean": mean(map(mean, diff)), "interval_95": two_level_bootstrap(diff, 455309),
                                 "different_choices": sum(r["selected"][a] != r["selected"][b] for r in rows)}
    return info


def confirm(frozen, test_summary, destination, jobs):
    inputs = frozen.read_bytes()
    assert test_summary["frozen_sha256"] == hashlib.sha256(inputs).hexdigest()
    sources = {key(row): row for row in json.loads(inputs)}
    choices = []
    for task in TASKS:
        eligible = [(x["mean_test_delta"], row["seed"], x["index"]) for row in test_summary["by_seed"]
                    if row["task"] == task for x in row["candidates"] if x["supported"]]
        if eligible:
            delta, seed, index = min(eligible)
            source = sources[task, seed]
            proposals = source["anchor"]["proposals"]
            choices.append({**source, "original_index": index, "previous_test_delta": delta,
                            "anchor": {**source["anchor"], "proposals": [proposals[0], proposals[index]]}})
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "frozen.json"
    if path.exists():
        assert json.loads(path.read_text()) == choices
    else:
        save(path, choices)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    target = destination / "batches"
    batches(choices, target, "confirm", jobs, sha)
    return summarize_confirmation(path, load(target))


def summarize_confirmation(frozen, raw):
    sha = hashlib.sha256(frozen.read_bytes()).hexdigest()
    choices = json.loads(frozen.read_bytes())
    assert all(r["frozen_sha256"] == sha for r in raw)
    by_key = indexed(raw, choices, "confirm")
    results = []
    for choice in choices:
        stats = combine(by_key, choice["anchor"], "confirm")
        assert set(stats["suffixes"]).isdisjoint(choice["screen"]["suffixes"])
        proposal = candidate_stats(choice["anchor"]["proposals"][1]["roles"], stats["deltas"][1],
                                   stats["finishes"], choice["seed"], choice["original_index"])
        results.append({"task": choice["task"], "seed": choice["seed"], "lock": choice["anchor"]["lock"],
                        "previous_test_delta": choice["previous_test_delta"], "cpu_seconds": stats["cpu_seconds"],
                        **proposal})
    return {"frozen_sha256": sha, "results": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    verbs = cli.add_subparsers(dest="verb", required=True)
    for verb in ("propose", "screen", "freeze", "test", "summarize"):
        cmd = verbs.add_parser(verb)
        cmd.add_argument("path", type=Path)
        if verb != "propose":
            cmd.add_argument("second", type=Path)
        if verb == "freeze":
            cmd.add_argument("output", type=Path)
        if verb in ("propose", "screen", "test"):
            cmd.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    step = verbs.add_parser("confirm")
    step.add_argument("frozen", type=Path)
    step.add_argument("summary", type=Path)
    step.add_argument("destination", type=Path)
    step.add_argument("--jobs", type=int, choices=range(1, 5), default=4)
    summary = verbs.add_parser("summarize-confirmation")
    summary.add_argument("frozen", type=Path)
    summary.add_argument("batches", type=Path)
    args = cli.parse_args()
    if args.verb == "propose":
        proposals(args.path, args.jobs)
    elif args.verb == "screen":
        batches(load(args.path), args.second, "screen", args.jobs)
    elif args.verb == "freeze":
        emit(freeze(load(args.path), load(args.second), args.output))
    elif args.verb == "test":
        frozen = args.path.read_bytes()
        batches(json.loads(frozen), args.second, "test", args.jobs, hashlib.sha256(frozen).hexdigest())
    elif args.verb == "confirm":
        emit(confirm(args.frozen, json.loads(args.summary.read_text()), args.destination, args.jobs))
    elif args.verb == "summarize-confirmation":
        emit(summarize_confirmation(args.frozen, load(args.batches)))
    else:
        emit(summarize(args.path, load(args.second)))


if __name__ == "__main__":
    main()

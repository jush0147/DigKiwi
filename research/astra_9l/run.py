"""Run a frozen paired cohort from the repository root, with per-process CPU caps."""
import argparse
import concurrent.futures
import csv
import gzip
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import time

ROOT = Path(__file__).resolve().parent
# (games per arm, goal, search, CPU seconds allowed per game)
COHORTS = {"dev": (12, 9, "visible", 60), "test": (24, 9, "visible", 60),
           "bridge": (4, 9, "visible", 60), "formal": (4, 9, "formal", 240), "transfer": (8, 100, "visible", 180), "natural": (8, 9, "visible", 60)}


def game(job):
    cohort, index, arm, binary, challenger = job
    _, goal, search, limit = COHORTS[cohort]
    source_domain = "formal" if cohort == "bridge" else cohort
    seed = int.from_bytes(hashlib.sha256(f"DigKiwi-astra-v1/{source_domain}/{index}".encode()).digest()[:8], "big")
    prefix = index % 4 if goal == 9 else 0
    stem = f"{cohort}-{index:02}-{arm}" if challenger == "cover" else f"{cohort}-{challenger}-{index:02}-{arm}"
    args = [str(binary), str(seed), str(goal), str(prefix), search, arm]
    payload = b""
    if cohort == "natural":
        source = ROOT / "raw" / f"transfer-debt-{index:02}-base.jsonl.gz"
        with gzip.open(source, "rt") as f:
            header, *turns, end = map(json.loads, f)
        seed = int(header["args"][0])
        entry = next(t for t in turns if t["turn"] >= 24 and t["g"] == 9)
        prefix = entry["turn"]
        args = [str(binary), str(seed), str(entry["spawned"]), str(prefix), search, arm, "natural"]
        payload = json.dumps([t["path"] for t in turns[:prefix]]).encode()
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = subprocess.run(["prlimit", f"--cpu={limit}:{limit}", "--", *args],
                            input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    wall = round(time.monotonic() - start, 3)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    if result.returncode not in (0, 137, -9):
        raise RuntimeError((args, result.stderr.decode()))
    events = [json.loads(line) for line in result.stdout.splitlines()]
    finish = events[-1] if result.returncode == 0 else {"status": "cpu_cap", "pieces": "", "cleared": ""}
    turns = [e for e in events if "turn" in e and e["turn"] >= prefix]
    at4 = next((t["turn"] - prefix for t in turns if t["remaining"] <= 4), "")
    out = ROOT / "raw" / (stem + ".jsonl.gz")
    out.write_bytes(gzip.compress(result.stdout, mtime=0))
    return dict(cohort=cohort,index=index,seed=seed,prefix=prefix,search=search,arm=arm,
                **finish,locks_to_r4=at4,cpu_s=round(cpu, 2),
                wall_s=wall,nodes=sum(t["nodes"] for t in turns))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cohort", choices=COHORTS)
    parser.add_argument("--challenger", choices=["cover","pace","debt","hand","safe"], default="cover")
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    count = COHORTS[args.cohort][0]
    jobs = [(args.cohort, i, arm, args.binary.resolve(), args.challenger) for i in range(count)
            for arm in (("base",args.challenger) if i % 2 == 0 else (args.challenger,"base"))]
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(game, jobs))
    with (ROOT / (args.cohort + "-" + args.challenger + ".csv")).open("w") as stream:
        writer = csv.DictWriter(stream, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

"""Run the frozen 8-case regression panel and the diagnostic 7-line fork."""
import csv
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()


def race(case):
    fork = case == "fork"
    i = 2 if fork else case
    policy = "certify-high" if fork else "bc4"
    prefix = 5 if fork else i % 4
    source = out.parent / f"ceiling_proof/validation-{i}-{policy}.jsonl.gz"
    data = subprocess.check_output(
        ["prlimit", "--cpu=150:150", "--", bins / "known_window", str(prefix),
         "96", "clearance-race", "retain-setup"],
        input=gzip.decompress(source.read_bytes()),
    )
    _, *rows, end = map(json.loads, data.splitlines())
    flag = {"finish": "--replay", "cap": "--replay-cap"}[end["status"]]
    subprocess.run([bins / "astra_9l", flag], input=data, check=True)
    (out / f"race-{case}.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    start = rows[prefix]["g"]
    # Before each lock; include the final lock if it digs at the stop point.
    remaining = [r["g"] for r in rows[prefix + 1:]] + [9 - end["cleared"]]
    first = next((i for i, g in enumerate(remaining, 1) if g < start), None)
    return [case, start, end["status"], end["pieces"], end["cleared"], first, end["policy_cpu_us"]]


with ThreadPoolExecutor(3) as pool:
    results = list(pool.map(race, [*range(8), "fork"]))
with (out / "races.csv").open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["case", "initial_g", "status", "locks", "total_dug", "first_dig", "cpu_us"])
    writer.writerows(results)

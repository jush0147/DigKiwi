"""Replay retained-setup policies on the archived finite 9L panel."""
import csv
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
cases = [int(v) for v in sys.argv[3:]] or list(range(8))


def run(index):
    prefix = index % 4
    source = out.parent / f"ceiling_proof/validation-{index}-bc4.jsonl.gz"
    args = [bins / "known_window", str(prefix), "96", mode, "retain-setup"]
    data = subprocess.check_output(
        ["prlimit", "--cpu=200:200", "--", *args],
        input=gzip.decompress(source.read_bytes()),
    )
    _, *rows, end = map(json.loads, data.splitlines())
    assert end["status"] in ("cap", "finish"), end
    replay_flag = "--replay-cap" if end["status"] == "cap" else "--replay"
    subprocess.run([bins / "astra_9l", replay_flag], input=data, check=True)
    (out / f"{mode}-{index}.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    zero = sum(r["plans"][-1]["digs"] == 0 for r in rows[prefix:])
    return [index, end["status"], end["pieces"], end["cleared"], zero, end["policy_cpu_us"]]


with ThreadPoolExecutor(3) as pool:
    results = list(pool.map(run, cases))
with (out / f"{mode}-{'-'.join(map(str, cases))}.csv").open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["index", "status", "pieces", "cleared", "zero_dig", "cpu_us"])
    writer.writerows(results)

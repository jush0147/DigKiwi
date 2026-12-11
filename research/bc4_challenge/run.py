"""Four fixed fresh 9L starts plus one archived failure; no parameter selection."""
import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()
cases = sys.argv[2:] or ["reg2", "a", "b", "c", "d"]


def measured(args, data=None):
    import tempfile
    with tempfile.TemporaryFile() as src, tempfile.TemporaryFile() as dst:
        src.write(data or b"")
        src.seek(0)
        with subprocess.Popen(["prlimit", "--cpu=600:600", "--", *args], stdin=src, stdout=dst) as child:
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
            if child.returncode:
                raise RuntimeError((args, child.returncode))
        dst.seek(0)
        return dst.read(), round(usage.ru_utime + usage.ru_stime, 3), usage.ru_maxrss


def run(case):
    if case == "reg2":
        src = out.parent / "ceiling_proof/validation-2-bc4.jsonl.gz"
        args = json.loads(gzip.open(src).readline())["args"]
    else:
        seed = int.from_bytes(hashlib.sha256(("digkiwi/paired-challenge/v1/" + case).encode()).digest()[:8], "big")
        args = [str(seed), "9", "0", "formal", "base"]
    base, base_cpu, base_rss = measured([bins / "astra_9l", *args])
    hybrid, cpu, rss = measured([bins / "known_window", args[2], "1024", "challenge", "retain-setup"], base)
    for name, data in [("base", base), ("hybrid", hybrid)]:
        last = json.loads(data.splitlines()[-1])
        verify = {"finish": "--replay", "cap": "--replay-cap"}[last["status"]]
        subprocess.run([bins / "astra_9l", verify], input=data, check=True)
        (out / f"{case}-{name}.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    _, *rows, end = map(json.loads, hybrid.splitlines())
    scored = rows[int(args[2]):]
    assert all(r["comparisons"] for r in scored)
    comps = [c for r in scored for c in r["comparisons"]]
    plans = [p for r in scored for p in r["plans"]]
    return [case, args[0], json.loads(base.splitlines()[-1])["pieces"], end["pieces"], end["status"],
            len(comps), sum(c["same"] for c in comps), sum(c["take"] for c in comps),
            sum(p["certified"] for p in plans), sum(q[2] == "UNKNOWN" for p in plans for q in p["queries"]),
            base_cpu, cpu, base_rss, rss]


with ThreadPoolExecutor(3) as pool:
    results = list(pool.map(run, cases))
with (out / ("results-" + "-".join(cases) + ".csv")).open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow("case seed baseline hybrid status comparisons same switches window_optima unknown_queries base_cpu hybrid_cpu base_rss_kib hybrid_rss_kib".split())
    writer.writerows(results)

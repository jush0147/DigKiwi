"""Replay through successive takeovers on C, then use formal BC-4 to finish."""
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()
header, *rows, end = map(json.loads, gzip.open(out.parent / "c-hybrid.jsonl.gz"))
switches = [i + 1 for i, row in enumerate(rows) if any(c["take"] for c in row["comparisons"])]
base = list(map(json.loads, gzip.open(out.parent / "c-base.jsonl.gz")))
keys = ["rows", "g", "q", "cur", "hold", "deadline"]
control = switches[0] - 1
assert all(rows[i]["path"] == base[i + 1]["path"] for i in range(control))


def run(k):
    data = subprocess.check_output(
        ["prlimit", "--cpu=180:180", "--", binary, header["args"][0], "9", str(k),
         "formal", "base", "continuation"],
        input=json.dumps([row["path"] for row in rows[:k]]).encode())
    _, *trace, last = map(json.loads, data.splitlines())
    assert all(a[key] == b[key] for a, b in zip(trace[:k + 1], rows[:k + 1]) for key in keys)
    assert last["status"] == "finish"
    subprocess.run([binary, "--replay"], input=data, check=True)
    if k == control:
        assert [r["path"] for r in trace] == [r["path"] for r in base[1:-1]]
    (out / f"c-after-{k}.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    return dict(prefix=k, takeovers=sum(v <= k for v in switches), total=k + last["pieces"])


with ThreadPoolExecutor(3) as pool:
    result = list(pool.map(run, [control, *switches]))
(out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
print(result)

"""Check the exact value of every replaced incumbent, including timed runs."""
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

folder = Path(__file__).resolve().parent
base = folder / "evidence"
jobs = list(map(json.loads, (base / "jobs.jsonl").read_text().splitlines()))
traces = list(map(json.loads, gzip.open(base / "traces.jsonl.gz")))
names = ["plain", "rank", "reserve", "one", "two", "three", "forced", "hybrid", "rank1024"]
cases = {j for j, v in enumerate(jobs) if v["kind"] in ("choice", "gap")}


def check(record):
    total = Counter()
    revised = []
    for j, hits in record:
        values = jobs[j]["arms"]
        target = jobs[j]["values"][1]
        for (_, a, old, *_), (_, b, new, *_) in zip(hits, hits[1:]):
            if a == b:
                assert old & new == old
            else:
                assert old.bit_count() == len(values[a])
                assert len(values[a]) < new.bit_count() <= len(values[b])
                total["changes_all_jobs"] += 1
        if j not in cases or not hits:
            continue
        total["any"] += 1
        first, last = hits[0][1], hits[-1][1]
        total["first_opt"] += len(values[first]) == target
        total["last_opt"] += len(values[last]) == target
        if first != last:
            revised.append(j)
            total["changed"] += 1
            total["changed_outside_135"] += jobs[j]["ref"][0] != 48
            total["improved_to_opt"] += len(values[last]) == target
            total["gain"] += len(values[last]) - len(values[first])
    return dict(total, jobs=sorted(revised))


summary = {m: check((j, r[k][-1]) for j, r in enumerate(traces)) for k, m in enumerate(names)}
for flag in "fr":
    records = {}
    with gzip.open(base / f"time-{flag}.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            j = int(r["job"])
            if j < 0:
                continue
            hits = [x.split() for x in r["events"].split("|") if x]
            records.setdefault(r["method"], []).append((j, [(int(t), k, int(m))
                                                             for t, k, m in hits if int(t) <= 3000]))
    for m, data in records.items():
        summary[flag+"-"+m] = check(data)
pair = json.loads((folder.parent / "dig_language/evidence/twins.json").read_text())["fork"]["pair"]
conflicts = []
for j, job in enumerate(jobs):
    if job["ref"][:3] != [48, 4, 165] or job["obs"]["last"] != "IJ":
        continue
    trace = traces[j][4]
    n, key, mask = trace[-1][-1][:3]
    assert key == "2/2/7/-1" and mask == 33
    conflicts.append([j, job["obs"]["ready"][1:], job["values"], n])
assert sorted(x[1] for x in conflicts) == sorted(pair["hidden"])
summary["prior_16"] = conflicts
out = json.dumps(summary, separators=(",", ":")) + "\n"
p = base / 'switches.json'
if "--save" in sys.argv:
    with p.open("x") as f:
        f.write(out)
else:
    assert p.read_text() == out
print({k: v for k, v in summary["two"].items() if k != "jobs"})
print("Prior conflicts", len(conflicts), Counter(tuple(r[2]) for r in conflicts), max(r[3] for r in conflicts))

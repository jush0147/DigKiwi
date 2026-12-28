"""Recompute counts, paired decisions and clock diagnostics from raw traces."""
import csv
import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path

base = Path(__file__).resolve().parent / "evidence"
methods = ["plain", "rank", "reserve", "one", "two", "three", "forced", "hybrid", "rank1024"]
timed = ["rank", "reserve", "two", "three", "hybrid"]


def read(name):
    p = base / name
    return gzip.open(p, 'rt') if name.endswith(".gz") else p.open()


def rows(name):
    with read(name) as f:
        return list(map(json.loads, f))


jobs = rows('jobs.jsonl')
totals = rows('totals.jsonl')
traces = rows('traces.jsonl.gz')
assert len(jobs) == len(traces)
assert all(len(t) == len(methods) for t in traces)
main = [j for j, x in enumerate(jobs) if x["kind"] in ("choice", "gap")]
other = [j for j in main if jobs[j]['ref'][0] != 48]
groups = dict(choice_and_gap=main, exclude_135=other)
for k in ("gap", "delay", "zero", "same"):
    groups[k] = [i for i, j in enumerate(jobs) if j["kind"] == k]
for h in (5, 6, 7):
    groups[f"need_{h}"] = [j for j in main if len(jobs[j]["obs"]["h"]) == h]


def score(j, events):
    target = jobs[j]["values"][1]
    prior = 0
    for _, key, mask in events:
        valid = sum(1 << "IOTSZJL".index(x) for x in jobs[j]["arms"][key])
        assert mask & ~valid == 0 and prior < mask.bit_count() <= target
        prior = mask.bit_count()
    if not events:
        return [0] * 6
    first = len(jobs[j]["arms"][events[0][1]])
    last = len(jobs[j]["arms"][events[-1][1]])
    return [1, int(first == target), int(last == target), int(prior == target), last, prior]


def group_summary(indices, data, baseline):
    output = {"n": len(indices), "target_sum": sum(jobs[j]["values"][1] for j in indices)}
    for m, arr in data.items():
        values = [sum(arr[j][k] for j in indices) for k in range(6)]
        for k in (4, 5):
            delta = [arr[j][k] - data[baseline][j][k] for j in indices]
            values += [sum(d > 0 for d in delta), sum(d < 0 for d in delta)]
        output[m] = values
    return output


def aggregate(numbers):
    t = sorted(numbers)
    return [sum(t), *(t[math.ceil(len(t) * p / 100) - 1] for p in [50, 95, 99, 100]),
            sum(x > 3000 for x in t), sum(x > 250000 for x in t)]


def load_csv(name, order):
    results = {m: {} for m in order}
    with read(name) as f:
        source = csv.DictReader(f)
        init = next(source)
        assert init['method'] == 'setup'
        for r in source:
            j = int(r['job'])
            table = results[r['method']]
            assert j not in table
            table[j] = r
    assert all(len(t) == len(jobs) for t in results.values())
    return int(init['microseconds']), results


def timings(init, data):
    return dict(setup=init, **{m: aggregate(int(r["microseconds"]) for r in table.values())
                               for m, table in data.items()})


out = {}
for name in ["counts", "loss", "sizes"]:
    out[name] = dict(sum((Counter(r[name]) for r in totals), Counter()))
with read("audit-bounds.csv") as f:
    audit = list(csv.DictReader(f))
    assert len(audit) == len(jobs)
    out["audit"] = {field: sum(int(x[field]) for x in audit) for field in list(audit[0])[1:]}
out["work"] = {m: [sum(r[k][i] for r in traces) for i in range(7)] for k, m in enumerate(methods)}
for budget in [16, 64, 256]:
    data = {m: [score(j, [ev[:3] for ev in row[k][-1] if ev[0] <= (1024 if k == 8 else budget)])
                for j, row in enumerate(traces)] for k, m in enumerate(methods) if k < 8 or budget == 256}
    out[str(budget)] = {key: group_summary(ids, data, 'rank') for key, ids in groups.items()}
out["finished"] = {m: sum(not traces[j][k][5] for j in main) for k, m in enumerate(methods)}
for flag in ['f', 'r']:
    out['cost-'+flag] = timings(*load_csv('cost-'+flag+'.csv.gz', methods))
    init, records = load_csv('time-'+flag+'.csv.gz', timed)
    out['time-'+flag] = timings(init, records)
    for limit in [1000, 3000]:
        data = {}
        for m, table in records.items():
            data[m] = []
            for j in range(len(jobs)):
                events = []
                for ev in table[j]['events'].split('|'):
                    if not ev:
                        continue
                    t, key, mask = ev.split()
                    assert int(t) <= int(table[j]['microseconds'])+1
                    if int(t) <= limit:
                        events.append((int(t), key, int(mask)))
                data[m].append(score(j, events))
        out[f"{flag}{limit}"] = {k: group_summary(ids, data, 'rank') for k, ids in groups.items()}
s = json.dumps(out, indent=1) + "\n"
path = base / 'summary.json'
if "--save" in sys.argv:
    with path.open('x') as f:
        f.write(s)
else:
    assert s == path.read_text()
print('All counts and times match. Columns for each method are described in METHOD.md.')
for key in ['256', 'f1000', 'r1000', 'f3000', 'r3000']:
    print(key, out[key]['choice_and_gap'])

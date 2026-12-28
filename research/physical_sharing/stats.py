"""Summarize published runs. CPU clocks are coarse on small observations."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent / "evidence"
rows = [json.loads(s) for s in (root / "checks.jsonl").read_text().splitlines()]
assert len(rows) == 138
for column in ("solo", "shared", "test"):
    counts = Counter()
    for r in rows:
        counts.update(r[column])
    for key in ("maxExtra", "longest"):
        if column == "test":
            counts[key] = max(r[column][key] for r in rows)
    print(column, counts)
print("no motion calls", sum(not r["shared"]["asked"] for r in rows))
ids = [(r["panel"], str(r["i"])) for r in rows]
for name in ("bench", "reverse"):
    with (root / (name + ".csv")).open() as f:
        data = list(csv.DictReader(f))
    assert data[0]["panel"] == "compile"
    assert [(r["panel"], r["index"]) for r in data[1:]] == (ids if name == "bench" else ids[::-1])
    for key in ("forward", "solo", "shared"):
        cpu = lambda r: int(r[key + "_us"])
        wall = lambda r: int(r[key + "_wall_us"])
        us = [wall(r) for r in data[1:]]
        print(name, key, "CPU s", sum(map(cpu, data)) / 1e6,
              "wall s", sum(map(wall, data)) / 1e6,
              "CPU s excluding reference 135",
              sum(cpu(r) for r in data if (r["panel"], r["index"]) != ("reference", "135")) / 1e6,
              "median ms", statistics.median(us) / 1000, "over 250 ms", sum(t > 250000 for t in us))
d = json.loads((root / "history.json").read_text())
for label, test in [
    ("any", lambda r: True),
    ("survives", lambda r: r["passes"]),
    ("rescued", lambda r: any(p[4] for p in r["passes"])),
    ("chosen", lambda r: any(p[4] and p[5] for p in r["passes"])),
    ("followed", lambda r: any(p[6] for p in r["passes"])),
]:
    subset = [r for r in d["cases"] if test(r)]
    print(label, len(subset), "jobs", len({(r["game"], r["lock"]) for r in subset}),
          "decisions", len({r["game"] for r in subset}), "games")

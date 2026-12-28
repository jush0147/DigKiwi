"""Equal physical placements with different motion outcomes on the saved menus."""
import csv
import gzip
import json
from collections import Counter
from itertools import combinations, zip_longest
from pathlib import Path
from statistics import median
import sys

base = Path(__file__).resolve().parent
folder = base / "evidence"
archive = base.parent / "conditional_covers/evidence"


def bound(a, b):
    for r, (u, v) in enumerate(zip_longest(a, b, fillvalue=0)):
        if u != v:
            vacancies = [10 - w.bit_count() for w in a[:r]]
            savings = sorted((x - 1 for x in vacancies), reverse=True)[:2]
            return r, 1 + sum(vacancies) - sum(savings)
    return None


def census():
    out = []
    overall = Counter()
    labels = [json.loads(s) for s in (archive / "results.jsonl").read_text().splitlines()]
    with gzip.open(archive / "graphs.jsonl.gz") as f:
        for k, line in enumerate(f):
            row = json.loads(line)
            states = []
            for node in row["physical"][5]:
                g, t, d, held, bag, *cap = node.split("/")
                assert t == "5"
                states.append(((int(g), int(d), held, bag), [int(x) for x in cap]))
            scores = [[int(x, 16) for x in v] for v in row["term"]]
            counts, distinct, changed, forks = Counter(), set(), [], []
            for parent, children in enumerate(row["raw"][4]):
                for i, j in combinations(children, 2):
                    p, a = states[i]
                    q, b = states[j]
                    if p != q or p[1] != 3:
                        continue
                    counts["eligible"] += 1
                    cutoff = bound(a, b)
                    if cutoff is None or cutoff[1] <= 18:
                        continue
                    if p[0] + max(len(a), len(b)) >= 20:
                        counts["high"] += 1
                        continue
                    distinct.add((min(i, j), max(i, j)))
                    left = any(x & ~y for x, y in zip(scores[i], scores[j]))
                    right = any(y & ~x for x, y in zip(scores[i], scores[j]))
                    counts["kept"] += 1
                    if left or right:
                        changed.append([parent, i, j, *cutoff, int(left), int(right)])
                    if left and right:
                        forks.append([parent, i, j])
            counts["unique"] = len(distinct)
            counts["changed"] = len(changed)
            counts["distinctChanges"] = len({tuple(sorted(z[1:3])) for z in changed})
            counts["forks"] = len(forks)
            counts["distinctForks"] = len({tuple(sorted(z[1:])) for z in forks})
            overall.update(counts)
            out.append([labels[k]["panel"], labels[k]["i"], dict(counts), changed])
    print("pairs", overall, "inputs with changes", sum(bool(s[-1]) for s in out))
    target = folder / "pairs.jsonl"
    raw = "".join(json.dumps(s, separators=(",", ":")) + "\n" for s in out)
    if sys.argv[1:] == ["--save"]:
        with target.open("x") as f:
            f.write(raw)
    else:
        assert target.read_text() == raw


def costs(name, file):
    methods = ["old", "words", "three", "mixed"]
    records = [json.loads(line) for line in (folder / (file + ".jsonl")).read_text().splitlines()]
    print(name or "positive", len(records))
    for j, method in enumerate(methods):
        summary = Counter()
        for r in records:
            data = r[2 + j]
            summary["prefix_or_all_edges"] += data["stats"]["edges"]
            summary["suffix_edges"] += data.get("late", {}).get("edges", 0)
            summary["gates"] += sum(d["tests"] for d in data.get("gates", []))
            summary["cut"] += sum(d["cut"] for d in data.get("gates", []))
            summary["table"] += sum(d["states"] for d in data.get("gates", []))
        print(method, dict(summary))
    for order in ("forward", "backward"):
        with (folder / (name + order + ".csv")).open() as f:
            setup, *rows = list(csv.DictReader(f))
        for method in methods:
            v = [s for s in rows if s["method"] == method]
            if order == "backward":
                v.reverse()
            assert [(s["panel"], int(s["index"])) for s in v] == [tuple(r[:2]) for r in records]
            wall = [int(s["wall_us"]) / 1000 for s in v]
            total = sum(int(s["cpu_us"]) for s in v + [setup])
            other = total - sum(int(s["cpu_us"]) for s in v if
                                (s["panel"], s["index"]) == ("reference", "135"))
            print(order, method, "CPU s", total / 1e6, "excl. ref 135", other / 1e6,
                  "median/max ms", median(wall), max(wall), "over 250", sum(t > 250 for t in wall))


census()
costs("", "checks")
costs("zero-", "zeros")

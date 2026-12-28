"""Compare two graphs on all depth requirements without enumerating policies."""
import csv
import gzip
import json
import sys
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import prod
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")
BASE = Path(__file__).with_name("evidence")
old = BASE.parents[1] / "horizon_reversal" / "evidence" / "panels.jsonl"


def load(path):
    with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as f:
        yield from map(json.loads, f)


def top(n):
    return (1 << n) - 1


def bits(indices):
    return sum(1 << i for i in set(indices))


def minimal(seq):
    small = set()
    for m in sorted(set(seq) - {0}, key=int.bit_count):
        if not any(x & m == x for x in small):
            small.add(m)
    return small


def minimum(family, choice):
    assert all(choice & m for m in family)
    # All smaller candidate sets can be extended to one of this size.
    candidates = sorted({i for m in family for i in range(m.bit_length()) if m >> i & 1})
    assert not any(all(bits(a) & m for m in family)
                   for a in combinations(candidates, choice.bit_count() - 1))


def verify(g, r, prior):
    # Joint masks keep raw and reduced states side by side. For each test
    # the two root bits must agree, including infeasible demands.
    raw, small = g["raw"], g["small"]
    n = [len(l) for l in raw] + [len(g["term"])]
    assert n == r["stats"]["physical"]
    assert len(set(g["reps"])) == len(g["reps"])
    assert all(0 <= j < n[5] for j in g["reps"])
    sizes = g["sizes"]
    count = prod(sizes)
    terminal = [list(map(lambda x: int(x, 16), row)) for row in g["term"]]
    terminal.extend(terminal[j] for j in g["reps"])
    for a, b, c, d in terminal:
        assert a and not (d & ~c or c & ~b or b & ~a)
        assert a.bit_length() <= count
    graph = []
    for t in range(5):
        merged = [bits(a) for a in raw[t]] + [bits(a) << n[t+1] for a in small[t]]
        retained = []
        for i, actions in enumerate(raw[t]):
            keys = g["labels"][t][i]
            keep = set(g["retained"][t][i])
            assert keep and keep <= set(keys)
            retained.append(bits(j for k, j in zip(keys, actions) if k in keep))
        graph.append((merged, retained))
    full = [top(len(a)) for a, _ in graph] + [top(len(terminal))]
    @lru_cache(maxsize=None)
    def project(t, m):
        edges, kept = graph[t]
        ans = bits(i for i, a in enumerate(edges) if m & a)
        assert ans & top(n[t]) == bits(i for i, a in enumerate(kept) if m & a)
        if not t:
            assert ans in (0, 3)
        return ans

    # Transpose the four terminal masks. Python integer parsing keeps the
    # order of the paired state bits exact even for thousands of states.
    cells = [{full[5]} for _ in range(count)]
    for k in range(4):
        columns = (format(m[k], f"0{count}b") for m in reversed(terminal))
        for i, v in enumerate(zip(*columns)):
            cells[count-1-i].add(int("".join(v), 2))
    root = []
    for t in range(4, -1, -1):
        step = sizes[t+1]
        after = []
        for i in range(0, len(cells), step):
            acc = {full[t+1]}
            for b in cells[i:i+step]:
                acc = {x & y for x in acc for y in b}
            if not t:
                root.append({m & top(n[1]) for m in acc})
            after.append({project(t, m) for m in acc})
        cells = after
    assert len(root) == sizes[0]
    for j, u in enumerate(prior["rows"][0]["byU"]):
        if u not in r["info"]:
            assert not prior["rows"][0]["byU"][u]["top"]
            continue
        info = r["info"][u]
        live = int(info["live"], 16)
        joint = minimal(m & live for m in root[j])
        assert joint == {int(m, 16) for m in info["joint"]}
        minimum(joint, int(info["safe"], 16))
        # A singleton requirement is independent of reveal timing.
        supports = set()
        for step in prior["rows"]:
            a = step["byU"][u]["actions"]
            masks = [int(a.get(keys[0], [0, 0, "0"])[2], 16) for keys in r["keys"]]
            for l in range(step["perU"]):
                supports.add(bits(i for i, mask in enumerate(masks) if mask >> l & 1))
        one = minimal(supports)
        assert one == {int(m, 16) for m in info["one"]}
        minimum(one, int(info["fixed"], 16))
    project.cache_clear()


stats = Counter()
result = list(load(BASE / "results.jsonl"))
for graph, r, prior in zip(load(BASE / "graphs.jsonl.gz"), result, load(old), strict=True):
    assert [r["panel"], r["i"], r["id"]] == [prior["panel"], prior["i"], prior["id"]]
    verify(graph, r, prior)
    for j, u in enumerate(prior["rows"][0]["byU"]):
        if u not in r["info"]:
            continue
        item = r["info"][u]
        n, s = [int(item[k],16).bit_count() for k in ("live","safe")]
        stats["queries"] += 1
        stats["original moves"] += n
        stats["kept moves"] += s
        stats["one option at start"] += n == 1
        stats["one suffices"] += s == 1
        stats["width", s] += 1
        stats["distinct constraints"] += set(item["joint"]) != set(item["one"])
        stats["wrong fixed"] += any(not (int(m,16) & int(item["fixed"],16)) for m in item["joint"])
        separate = sum(a[j] for a in r["scores"][:4])
        shared = r["scores"][4][j]
        upper = sum(step["byU"][u]["oracle"]*(prod(graph["sizes"][1:])//step["perU"]) for step in prior["rows"])
        assert shared <= separate <= upper
        stats["one policy reaches oracle"] += shared == upper
        stats["tradeoff"] += shared < separate
        stats["hidden conflict"] += shared < separate == upper
assert len(result) == 138
print("All paired signatures agree", stats)
print("State and edge totals", [[sum(r["sizes"][k][i] for r in result) for i in range(2)] for k in range(4)])
print("Pair totals", [sum(v["pairs"][k] for r in result for v in r["info"].values()) for k in range(4)])
if (BASE / "bench.csv").exists():
    with (BASE / "bench.csv").open() as f:
        bench = list(csv.DictReader(f))
    assert [(r["panel"],r["i"]) for r in result] == [(r["panel"],int(r["index"])) for r in bench]
    print("Thread CPU microseconds", {k: sum(int(row[k]) for row in bench) for k in bench[0] if k.endswith("_us")})

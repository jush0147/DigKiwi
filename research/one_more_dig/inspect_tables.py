"""Fast arithmetic and information-order check, using only Python's standard library.

Run without -O. No move generation, motion check or geometric completeness claim.
"""
import csv
import json
from itertools import combinations
from pathlib import Path

BASE = Path(__file__).with_name("evidence")
PIECES = "IOTSZJL"
if not __debug__:
    raise RuntimeError("Run without -O to check assertions")


def load(name):
    return [json.loads(s) for s in (BASE / (name + ".jsonl")).read_text().splitlines()]


def labels(mask):
    return {c for j, c in enumerate(PIECES) if mask & (1 << j)}


def audit(r):
    pool = labels(r["bag"])
    family = {x: (pool - {x} or set(PIECES)) for x in pool}
    assert sum(map(len, family.values())) == r["total"]
    rows = {}
    for step, masks in r["roots"].items():
        rows[step] = {}
        for x, m in zip(PIECES, masks, strict=True):
            assert labels(m) <= family.get(x, set())
            rows[step][x] = labels(m)
    fixed = max((sum(map(len, v.values())) for v in rows.values()), default=0)
    legal = early = 0
    words = set()
    assert set(r["first"]) == labels(r["M"])
    for x in pool:
        choices = [v[x] for v in rows.values()]
        best = max(map(len, choices), default=0)
        legal += best
        early += len(set().union(*choices))
        if x not in r["first"]:
            assert not best
            continue
        f = r["first"][x]
        step = "/".join(map(str, f["step"]))
        assert f["fallback"][0] == f["step"]
        assert sum(s[-1] == -1 for s in f["fallback"]) == 4
        assert len(f["fallback"]) <= 6
        ys = labels(f["win"])
        assert len(ys) == best
        if best:
            assert rows[step][x] == ys
        for y in ys:
            words.add(x + y)
            route = r["proofs"][x + y]
            assert route[0] == f["step"]
            assert len(route) <= 7 and sum(s[-1] == -1 for s in route) == 5
    assert words == set(r["proofs"])
    assert r["keys"] == r["gravity"] == [fixed, legal, early]


for name in ("reference", "partial", "split"):
    data = load(name)
    for row in data:
        audit(row)
    reverse = []
    for a, b in combinations(data, 2):
        if a["id"][:3] != b["id"][:3]:
            continue
        if labels(a["M"]) < labels(b["M"]):
            a, b = b, a
        if labels(a["M"]) > labels(b["M"]) and a["keys"][1] < b["keys"][1]:
            reverse.append(tuple(a["id"][:3]))
    print(name, len(data), "rows,", len(reverse), "reversals at", len(set(reverse)), "decisions")

holes = "013456789"
with (BASE / "board29.csv").open() as f:
    table = list(csv.DictReader(f))
proofs = load("opening")
assert len(proofs) == len(table) == 43
scores = [[int(row["h" + c]) for c in holes] for row in table]
for job, row, counts in zip(proofs, table, scores, strict=True):
    a = job["a"]
    assert a["piece"] == row["piece"] == PIECES[a["step"][0]]
    assert a["step"][1:] == [int(row[k]) for k in ("rotation", "x", "y")]
    for h, score in zip(holes, counts):
        choices = {}
        v = job["values"][h]
        assert score == v["score"] == len(v["results"])
        for (x, y), route in v["results"].items():
            assert x != y and {x, y} <= labels(95)
            assert choices.setdefault(x, route[0]) == route[0]
            assert len(route) <= 7 and sum(s[-1] == -1 for s in route) + a["dig"] == 5

best = [max(column) for column in zip(*scores)]
assert best == [scores[6 if int(c) >= 8 else 8][j] for j, c in enumerate(holes)]
assert sum(best) == 262 and max(map(sum, scores)) == 240
for item in json.loads((BASE / "barriers.json").read_text())["cases"]:
    for record in item["bound"].values():
        assert sum(record["groups"].values()) == record["ways"]
        for group in record["groups"]:
            t, missing = map(int, group.split("/"))
            assert missing > 4 * (6 - t)
print("43 openings. Best fixed 240/270, adaptive 262/270. All stored obstruction counts pass.")

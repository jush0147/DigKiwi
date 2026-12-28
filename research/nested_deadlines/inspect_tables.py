"""Arithmetic and reveal-order audit. Full physical checks require Node 24."""
import csv
import json
from itertools import combinations
from functools import reduce
from operator import or_
from pathlib import Path
from statistics import median

if not __debug__:
    raise RuntimeError("Assertions must be enabled")

BASE = Path(__file__).with_name("evidence")
TYPES = "IOTSZJL"


def rows(name):
    return [json.loads(line) for line in (BASE / (name + ".jsonl")).read_text().splitlines()]


def frontier(points):
    out = []
    for a, b in sorted(set(points), reverse=True):
        if not out or b > out[-1][1]:
            out.append([a, b])
    return out


def recompute(row):
    n = len(row["table"])
    nv = n - 1 or 7
    nw = nv - 1 or 7
    scores = [[0, 0]]
    for entries in row["table"].values():
        options = [(0, 0)]
        for mask, counts, unions in entries.values():
            assert len(counts) == len(unions) == 7
            for j, (count, union) in enumerate(zip(counts, unions)):
                assert 0 <= count <= union.bit_count() <= nw
                if not mask & (1 << j):
                    assert union == 0
            options.append((mask.bit_count() * nw, sum(counts)))
        scores = frontier((a + c, b + d) for a, b in scores for c, d in options)
    assert scores == row["curve"]
    assert scores[0][0] == row["short"] * nw
    return scores


def check_policy(record, witness):
    # Policy trees must agree through lock one on each U and through
    # lock two on each UV, even when the terminal score differs.
    assert [p["counts"][1:] for p in witness["cases"]] == record["curve"]
    for policy in witness["cases"]:
        assert len(policy["routes"]) == policy["counts"][0]
        assert sum(len(r) + 1 for r in policy["routes"].values()) == policy["locks"]
        first, second = {}, {}
        for (u, v, w), keys in policy["routes"].items():
            bag = set(record["table"])
            for letter in u + v + w:
                if not bag:
                    bag.update(TYPES)
                bag.remove(letter)
            assert first.setdefault(u, keys[0]) == keys[0]
            assert second.setdefault((u, v), keys[1]) == keys[1]
            assert 4 <= len(keys) <= 8
            assert all(ks[-1] == "HD" and len(ks) <= 40 for ks in keys)


all_rows = {}
for panel, n in [("reference", 186), ("partial", 252), ("wide21", 1)]:
    data = rows(panel)
    assert len(data) == n
    conflict = []
    for i, r in enumerate(data):
        assert i == r["i"]
        all_rows[panel, i] = r
        if len(recompute(r)) > 1:
            conflict.append(i)
    print(panel, "conflict indices", conflict)

for proof in rows("proofs"):
    check_policy(all_rows[proof["panel"], proof["index"]], proof)

with (BASE / "information.csv").open() as f:
    info = list(csv.DictReader(f))
assert len(info) == len(all_rows)
for r in info:
    row = all_rows[r["panel"], int(r["index"])]
    ev = ew = full = 0
    for actions in row["table"].values():
        columns = list(actions.values())
        ew += max((sum(mask.bit_count() for mask in v[2]) for v in columns), default=0)
        for j in range(7):
            ev += max((v[1][j] for v in columns), default=0)
            full += reduce(or_, (v[2][j] for v in columns), 0).bit_count()
    assert [ev, ew, full] == [int(r[key]) for key in ("early_V_at_a", "early_W_at_b", "full6")]
    assert row["curve"][-1][1] == int(r["legal6"]) <= min(ev, ew)

wide = all_rows["wide21", 0]
guarded = six = 0
for u, actions in wide["table"].items():
    for j, v in enumerate(TYPES):
        use_ccw = set(u + v) in ({"Z", "O"}, {"Z", "J"})
        mask, values, _ = actions["2/3/6/-1" if use_ccw else "2/2/6/-1"]
        guarded += 5 * ((mask >> j) & 1)
        six += values[j]
assert [guarded, six] == [210, 183]
assert wide["curve"] == [[210, 150], [205, 170], [200, 181]]
a = wide["table"]["O"]["2/2/6/-1"]
b = wide["table"]["O"]["2/3/6/-1"]
assert (a[0].bit_count(), sum(a[1]), b[0].bit_count(), sum(b[1])) == (5, 20, 6, 0)
hand = json.loads((BASE / "hand.json").read_text())["table"]
half, left = hand["T/-1/128/448"], hand["T/-1/128/192/128"]
assert sum(half["five"].values()) == 150 and sum(left["five"].values()) == 587
assert not left["six"]
assert left["debt"]["6/2"] == 12
assert sum(n for k, n in left["debt"].items() if k.startswith("7/") and k != "7/0") == 575
assert set(half["six"]) == {u + v for u, v in combinations("ITSJL", 2)} | {
    v + u for u, v in combinations("ITSJL", 2)
}
for k, item in hand.items():
    if len(item["five"]) == 6:
        assert k == "T/-1/128/192/128"
    if item["six"]:
        assert k == "T/-1/128/448"

cases = rows("board29")
values = {}
for r in cases:
    assert len(r["scores"]) == 9 and r["fifth"] not in r["scores"]
    values[int(r["fifth"]), r["col"]] = sum(s["curve"][-1][1] for s in r["scores"].values())
holes = sorted(set(h for h, _ in values))
assert len(holes) == 9
assert [sum(values[h, col] for h in holes) for col in (6, 8)] == [3701, 5275]
for h in holes:
    assert values[h, 6 if h >= 8 else 8] == max(values[h, 6], values[h, 8])
print("Board 29, fifth hole only", sum(max(values[h, 6], values[h, 8]) for h in holes), "/ 9720")

if (BASE / "timing.csv").exists():
    with (BASE / "timing.csv").open() as f:
        times = list(csv.DictReader(f))
    for panel in ("reference", "partial"):
        sample = [r for r in times if r["panel"] == panel]
        x, y = [[int(r[k]) for r in sample] for k in ("baseline_us", "fast_us")]
        print(panel, "thread CPU us", sum(x), sum(y), "medians", median(x), median(y),
              "slower", sum(b > a for a, b in zip(x, y)))

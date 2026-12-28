"""Recount opportunities and forced losses using archived bitsets (Python 3.10+)."""
from collections import Counter
from itertools import permutations
from pathlib import Path
from math import prod
import json
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")
BASE = Path(__file__).with_name("evidence")
TYPES = "IOTSZJL"


def records(name):
    return [json.loads(line) for line in name.read_text().splitlines()]


def best(cell):
    return {key for key, v in cell["actions"].items() if v[0] == cell["top"]}


def strict(x, y):
    a, b = int(x[1], 16), int(y[2], 16)
    return a != b and not (b & ~a)


def check(row):
    sizes = [row["mask"].bit_count()]
    for _ in range(5):
        sizes.append(sizes[-1] - 1 or 7)
    prev = None
    for k, s in enumerate(row["rows"], 6):
        assert s["k"] == k
        assert s["perU"] == prod(sizes[1:k-3])
        assert "".join(s["byU"]) == "".join(t for j, t in enumerate(TYPES) if row["mask"] >> j & 1)
        for u, cell in s["byU"].items():
            upper = s.get("upper", s["byU"])[u]
            for c in (cell, upper):
                union, top = 0, 0
                for n, bits, full in c["actions"].values():
                    bits, full = int(bits, 16), int(full, 16)
                    assert not bits & ~full and n == bits.bit_count()
                    assert full.bit_length() <= s["perU"]
                    top = max(top, n)
                    union |= full
                assert c["top"] == top and c["oracle"] == union.bit_count()
            for key, (n, _, full) in cell["actions"].items():
                f = int(full, 16)
                larger = upper["actions"][key]
                assert n <= larger[0] and not f & ~int(larger[2], 16)
                if prev:
                    a = prev["byU"][u]["actions"][key]
                    ratio = s["perU"] // prev["perU"]
                    assert n <= a[0] * ratio
                    while f:
                        j = (f & -f).bit_length() - 1
                        assert int(a[2], 16) >> (j // ratio) & 1
                        f &= f - 1
        prev = s
    if s["k"] != 9:
        assert not any(c["top"] for c in s.get("upper", s["byU"]).values())


data = records(BASE / "panels.jsonl")
counts, positive, gaps, oracle = Counter(), Counter(), Counter(), Counter()
labels = "panel,index,group,game,locked,U,k,k_max,k_total,next_if_k_best,next_max,next_total,strict_subset,motion_equal,short_moves,long_moves"
losses = [labels]
for panel in ["reference", "partial", "wide21"]:
    old = records(BASE.parents[1] / "nested_deadlines/evidence" / (panel + ".jsonl"))
    rows = [r for r in data if r["panel"] == panel]
    assert [r["i"] for r in rows] == [r["i"] for r in old if r["curve"][-1][1]]
    for row in rows:
        check(row)
        assert row["id"] == old[row["i"]]["id"]
        for s in row["rows"]:
            k = s["k"]
            for u, cell in s["byU"].items():
                if cell["top"]:
                    positive[panel, k] += 1
                    oracle[panel, k] += int(cell["oracle"] > cell["top"])
                if cell != s.get("upper", s["byU"])[u]:
                    gaps[panel, k] += 1
        for s, t in zip(row["rows"], row["rows"][1:]):
            k = s["k"]
            for u, y in t["byU"].items():
                if not y["top"]:
                    continue
                x = s["byU"][u]
                early, late = best(x), best(y)
                forced = max(y["actions"].get(a, [0])[0] for a in early)
                if forced == y["top"]:
                    assert early & late
                    continue
                assert not early & late
                both = all(c["byU"][u] == c.get("upper", c["byU"])[u] for c in (s, t))
                dominated = any(all(strict(x["actions"][a], x["actions"][b]) for b in late) for a in early)
                counts[panel, k, "reversal"] += 1
                counts[panel, k, "dominated"] += int(dominated)
                counts[panel, k, "zero"] += int(forced == 0)
                losses.append(",".join(map(str, [
                    panel, row["i"], *row["id"][:3], u, k, x["top"], s["perU"], forced, y["top"],
                    t["perU"], int(dominated), int(both), " ".join(sorted(early)), " ".join(sorted(late))
                ])))
    print(panel, "entries", len(rows))
    for k in range(6, 10):
        print("k", k, "positive", positive[panel, k], "oracle helps", oracle[panel, k],
              "motion gaps", gaps[panel, k], "next reversal/strict/zero",
              *[counts[panel, k, name] for name in ("reversal", "dominated", "zero")])

text = "\n".join(losses) + "\n"
if len(sys.argv) == 3 and sys.argv[1] == "--save":
    with open(sys.argv[2], "x") as f:
        f.write(text)
else:
    assert (BASE / "reversals.csv").read_text() == text
half, ccw = "2/2/6/-1", "2/3/6/-1"
sweep = json.loads((BASE / "examples.json").read_text())[:8]
assert {s["h"] for s in sweep} == {"7845938" + h + "6" for h in "01234579"}
for key in (half, ccw):
    print("fixed", key, sum(s["scores"].get(key, 0) for s in sweep))
assert sum(max(s["scores"].values(), default=0) for s in sweep) == 801

for u in "JZ":
    d = json.loads((BASE / (u + ".json")).read_text())
    cases = list(d["cases"].values())
    all_words = [u + "".join(s) for s in permutations(TYPES.replace(u, ""), 5)]
    for c in cases:
        assert list(c["routes"]) == all_words
        for key, scores in [("oracle", "upper"), ("actual", "totals")]:
            assert [sum(int(v) >= k for v in c[key]) for k in range(4, 10)] == c[scores]
        assert all(x >= y for x, y in zip(c["oracle"], c["actual"]))
    first, second = [{w for w, n in zip(all_words, c["oracle"]) if int(n) >= 7} for c in cases]
    if u == "J":
        assert first < second
        assert (len(first), len(second)) == (180, 480)
        assert sum(cases[1]["totals"]) - sum(cases[0]["totals"]) == 54
        assert [c["loss"] for c in cases] == [0, 0]
    else:
        assert first.isdisjoint(second)
        assert d["guard6"]["totals"] == [720, 600, 504, 18, 4, 0]
        def score_i(labels):
            return [sum(int(n) >= k for w, n in zip(all_words, labels) if w[1] == "I") for k in range(4, 10)]
        assert score_i(cases[0]["oracle"]) == [120, 120, 120, 72, 58, 1]
        assert score_i(cases[0]["actual"]) == [120, 120, 96, 72, 58, 1]
        assert score_i(d["guard6"]["actual"]) == [120, 120, 120, 0, 0, 0]
        assert {w[:3] for w, x, y in zip(all_words, cases[0]["oracle"], cases[0]["actual"]) if x != y} == {"ZIO"}
    print(u, "scores out of 720", [c["totals"] for c in cases])
r = next(r for r in data if r["panel"] == "reference" and r["i"] == 183)
early, wide = "6/3/5/1", "6/1/3/1"
assert best(r["rows"][1]["byU"]["T"]) == {early}
assert best(r["rows"][2]["byU"]["T"]) == {wide}
assert list(r["rows"][3]["upper"]["T"]["actions"]) == [wide]
assert r["rows"][3]["upper"]["T"]["top"] == 310
for key, scores in [(early, [30,120,150,0]), (wide, [30,114,216,308])]:
    assert [s["byU"]["T"]["actions"].get(key, [0])[0] for s in r["rows"]] == scores
print("Tables checked")

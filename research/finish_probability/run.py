"""Exact bag weights and conservative bounds for the two first-lock choices."""
import gzip
import itertools
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()
def trace(name):
    with gzip.open(out.parent / "bc4_challenge" / name) as f:
        return list(map(json.loads, f))[1:-1]

turn = 9
state = trace("c-hybrid.jsonl.gz")[turn]
history = trace("handoffs/c-after-8.jsonl.gz")[:turn + 1]
order = "IOTSZJL"
seen = history[0]["cur"] + "".join(history[0]["q"])
for before, after in zip(history, history[1:]):
    n = after["draws"] - before["draws"]
    assert [before["cur"], *before["q"]][n:] == [after["cur"], *after["q"]][:-n]
    seen += "".join(after["q"][-n:])
bag = set(order)
for p in seen:
    bag.remove(p)
    if not bag:
        bag = set(order)
assert sum(1 << order.index(p) for p in bag) == history[-1]["mask"]
for k in ("rows", "cur", "hold", "q", "deadline", "g"):
    assert state[k] == history[-1][k]
assert state["hold"] and set(state["deadline"]) == {" "} and state["g"] == 2
comp = state["comparisons"][0]
public = {k: state[k] for k in ("rows", "cur", "hold", "q", "g")}
arms = {"BC4": comp["base"], "search": comp["candidate"]}
def evaluate(job):
    arm, draws, budget = job
    r = dict(public, action=arms[arm], draws=list(draws), budget=budget)
    data = subprocess.check_output(["prlimit", "--cpu=90:90", "--", binary, "--finish-branch"],
                                   input=json.dumps(r).encode())
    return dict(arm=arm, draws=draws, budget=budget, **json.loads(data))

if __name__ == "__main__":
    data = []
    bounds = []
    with ThreadPoolExecutor(3) as pool:
        for budget in (7, 8):
            jobs = [(arm, "".join(draws), budget) for arm in arms
                    for draws in itertools.permutations(sorted(bag), budget - 6)]
            rows = list(pool.map(evaluate, jobs))
            data.extend(rows)
            for arm in arms:
                lower = upper = Fraction()
                for p in sorted(bag):
                    group = [r for r in rows if r["arm"] == arm and r["draws"][0] == p]
                    # Before the second reveal choose one common second-lock input.
                    votes = Counter(tuple(r["keys"][:1]) for r in group if r["status"] == "FOUND")
                    guaranteed = max(votes.values(), default=0)
                    if budget == 8 and any(r["arm"] == arm and r["draws"] == p and
                                           r["budget"] == 7 and r["status"] == "FOUND" for r in data):
                        guaranteed = len(group)
                    lower += Fraction(guaranteed, len(group)*len(bag))
                    upper += Fraction(sum(r["status"] != "PROVED-UNSAT" for r in group), len(group)*len(bag))
                assert lower <= upper
                bounds.append(dict(budget=budget, arm=arm, lower=str(lower), upper=str(upper)))
            (out / "branches.json").write_text(json.dumps(data, indent=2) + "\n")
            (out / "bounds.json").write_text(json.dumps(bounds, indent=2) + "\n")
            print(bounds[-2:], flush=True)

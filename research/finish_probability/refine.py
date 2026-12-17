"""Close the BC-4 policy lower bound; stop if the two bounds separate."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
import subprocess
from run import arms, binary, out, public

data = json.loads((out / "branches.json").read_text())
groups = {arm: {r["draws"]: r for r in data if r["budget"] == 8 and r["arm"] == arm}
          for arm in arms}
refinements = []
def solve(job):
    arm, draws, second, limit = job
    args = dict(public, action=arms[arm], draws=list(draws), budget=8, second=second, limit=limit)
    raw = subprocess.check_output(["prlimit", "--cpu=150:150", "--", binary, "--finish-branch"],
                                  input=json.dumps(args).encode())
    r = dict(arm=arm, draws=draws, second=second, limit=limit, **json.loads(raw))
    if second and r["status"] == "FOUND":
        r["keys"].insert(0, second)
    return r

def bounds(arm):
    group = groups[arm]
    prefixes = sorted({pair[0] for pair in group})
    lower = sum(max(Counter(r["keys"][0] for draws,r in group.items()
                            if draws[0] == p and r["status"] == "FOUND").values(), default=0)
                for p in prefixes)
    upper = sum(r["status"] != "PROVED-UNSAT" for r in group.values())
    return [Fraction(lower,len(group)), Fraction(upper,len(group))]

def store():
    intervals = {arm:list(map(str,bounds(arm))) for arm in groups}
    (out / "refinement.json").write_text(json.dumps(dict(bounds=intervals, runs=refinements), indent=2)+"\n")
    print(intervals, flush=True)

with ThreadPoolExecutor(2) as pool:
    # Require the same second move for all still-hidden draws after I.
    action = groups["BC4"]["IJ"]["keys"][0]
    jobs = [("BC4", pair, action, 2_000_000) for pair,r in groups["BC4"].items()
            if pair[0]=="I" and r["keys"][0]!=action]
    for r in pool.map(solve,jobs):
        refinements.append(r)
        if r["status"] == "FOUND":
            groups["BC4"][r["draws"]] = r
    store()
    pairs = sorted(pair for pair,r in groups["search"].items() if r["status"] == "UNKNOWN")
    for i in range(0,len(pairs),2):
        if bounds("BC4")[0] > bounds("search")[1]: break
        for r in pool.map(solve, [("search", p, None, 8_000_000) for p in pairs[i:i+2]]):
            refinements.append(r)
            groups["search"][r["draws"]] = r
        store()

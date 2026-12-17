from bounds import out
import json
from collections import Counter

def rows(name):
    return list(map(json.loads,(out/f"{name}.jsonl").read_text().splitlines()))

bounds = rows("bounds")
physical = {r["index"]:r for r in rows("physical")}
assert len(bounds)==200
assert set(physical)=={r["index"] for r in bounds if r["tests"][-1][1]=="RELAXED-POSSIBLE"}
groups = Counter()
optimal = []
for r in bounds:
    i = r["index"]
    lower = r["lower"]
    status = r["tests"][-1][1]
    if i in physical:
        status = physical[i]["tests"][0][1]
        if status == "PROVED-UNSAT":
            lower += 1
    assert lower <= min(r["witness"],r["trained"])
    if lower == r["witness"]:
        groups["base_optimal"] += 1
    elif status == "FOUND":
        groups["oracle_shorter"] += 1
    else:
        groups["unresolved"] += 1
    if lower == r["trained"] < r["witness"]:
        optimal.append(i)
public = rows("public")
assert len(public)==12
print(groups, "trained_shorter_certified",optimal)
print("geometry",Counter(r["tests"][-1][1] for r in bounds))
print("physical",Counter(r["tests"][0][1] for r in physical.values()))
print("seconds",sum(r["cpu_us"] for r in bounds+list(physical.values()))/1e6)
print("dev",[(r["index"],len(r["prefix"]),r["base"],r["pieces"]) for r in public])

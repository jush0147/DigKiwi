"""Replay every certified BC-4-first branch, including the fixed first lock."""
import json
import subprocess
from itertools import permutations
from run import arms, bag, binary, out, public

data = json.loads((out / "branches.json").read_text())
extra = json.loads((out / "refinement.json").read_text())["runs"]
policies = {}
for r in data + extra:
    if r["arm"] == "BC4" and r.get("budget",8) == 8 and r["status"] == "FOUND":
        policies[r["draws"]] = r["keys"]
assert set(policies) == {"".join(p) for p in permutations(bag, 2)}
for p in bag:
    assert len({keys[0] for draws,keys in policies.items() if draws[0] == p}) == 1

cert = {}
for draws, keys in sorted(policies.items()):
    args = dict(public, action=arms["BC4"], draws=list(draws), replay=keys, budget=8)
    result = json.loads(subprocess.check_output([binary,"--finish-branch"], input=json.dumps(args).encode()))
    assert result["remaining"][-1] == 0 and len(result["remaining"]) == 8
    cert[draws] = dict(keys=keys, **result)
(out / "policy.json").write_text(json.dumps(dict(root=public, first=arms["BC4"], branches=cert), indent=2)+"\n")
print("20/20 replayed")

"""Verify all incumbent chains, reproduce winning decisions, and build a route book."""
from search import game, solver, out, panel, public, read, run
import csv
import gzip
import json

summary = []
answers = []
for i in range(24):
    with gzip.open(out/"raw"/f"{i:03}.gz") as f:
        case = json.load(f)
    proof = json.loads((out/"raw"/f"{i:03}.json").read_text())
    seed, base = read(gzip.open(panel/f"{i:03}-formal.gz").read())
    assert seed == case["seed"] and proof["index"] == case["index"] == i
    assert case["original"] == [r["path"] for r in base]
    attempts = {(a["branch"],a["opening"]):a["paths"] for a in case["attempts"]}
    assert len(attempts) == sum(map(len,case["locks"]))
    for t,options in enumerate(case["locks"]):
        obs = {k:base[t][k] for k in public}
        assert options == json.loads(run([game,"--opening-locks"],obs))
        for n,lock in enumerate(options):
            actions = attempts[t,n]
            assert actions[:t+1] == case["original"][:t]+[lock["path"]]
            run([game,"--replay-finite-route"],dict(seed=seed,prefix=[],suffix=actions,shorter=len(actions)))
    best = case["original"]
    for change in case["changes"]:
        m = change["method"]
        if m["arm"]=="visible":
            t,n = m["branch"],m["opening"]
            prefix = attempts[t,n][:t+1]
            source,turns = read(run([game,seed,"9",str(t+1),"visible","base","fork9"],prefix))
            assert [r["path"] for r in turns] == attempts[t,n]
        else:
            source,turns = read(gzip.open(panel/f'{i:03}-{m["arm"]}.gz').read())
        assert seed==source
        moves = [row["path"] for row in turns]
        if "exact_from" in m:
            t = m["exact_from"]
            obs = {k:turns[t][k] for k in public}
            reply = json.loads(run([solver,"--bounded-finish"],obs))
            moves = moves[:t]+reply["route"]
        assert moves==change["paths"] and len(moves)==change["pieces"]<len(best)==change["previous"]
        run([game,"--replay-finite-route"],dict(seed=seed,prefix=[],suffix=moves,shorter=len(moves)))
        best = moves
    assert best == case["best"]
    lower = proof["lower"]
    assert lower<=len(best)==proof["query"]["witness"]
    with gzip.open(panel/f"{i:03}-preview512.gz") as f:
        old = min(len(base),json.loads(f.readlines()[-1])["pieces"])
    assert len(best)<=old
    cost = proof["result"]["cpu_us"]+proof["result"].get("offline_physical",{}).get("cpu_us",0)
    row = dict(index=i,seed=seed,base=len(base),prior=old,best=len(best),lower=lower,
               gap=len(best)-lower,attempts=len(attempts),checks=len(case["checks"]),
               search_s=round(case["cpu_seconds"],4),proof_s=round(cost/1e6,4))
    summary.append(row)
    answers.append(dict(**row,original=case["original"],route=best,
                        updates=[dict(method=x["method"],pieces=x["pieces"]) for x in case["changes"]]))
with (out/"index.csv").open("w") as f:
    writer = csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)
(out/"answers.json").write_text(json.dumps(answers,indent=2)+"\n")
print({k:sum(r[k] for r in summary) for k in ("base","prior","best","attempts","checks","search_s","proof_s")})
print("improved",sum(r["best"]<r["base"] for r in summary),
      "new",sum(r["best"]<r["prior"] for r in summary),
      "certified",sum(r["gap"]==0 for r in summary))

# Sensitivity check on the largest certified improvement.
query = json.loads((out/"raw/005.json").read_text())["query"]
result = json.loads(run([solver,"--offline-lower"],dict(query,disable_roof=True)))
assert result["lower"]==13
(out/"005-no-roof.json").write_text(json.dumps(result,indent=2)+"\n")

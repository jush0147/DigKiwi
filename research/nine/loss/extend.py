"""Spend extra CPU only on the remaining ambiguous openings, one at a time."""
import json
from trace import here, run, solver, game, read

records = json.loads((here/"refined.json").read_text())
for r in records:
    lo, hi = r["first_loss"]
    if lo == hi:
        continue
    assert (lo,hi)==(1,2)
    q = dict(r["retry"][0]["query"], limit=28500000, try_witness=False)
    answer = json.loads(run(["prlimit","--cpu=180:180","--",solver,"--offline-physical"],q))
    r["retry"].append(dict(prefix=1,query=q,**answer))
    status = answer["tests"][0][1]
    print(r["index"], answer["tests"],flush=True)
    if status == "FOUND":
        seed, _, base = read(r["index"],"nine")
        run([game,"--replay-finite-route"],dict(seed=seed,shorter=r["target"],
            prefix=[base[0]["keys"]], suffix=answer["route"]))
        r["first_loss"] = [2,2]
    elif status == "PROVED-UNSAT":
        r["first_loss"] = [1,1]
    else:
        assert status == "UNKNOWN"
(here/"final.json").write_text(json.dumps(records,indent=2)+"\n")

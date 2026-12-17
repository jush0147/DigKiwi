"""Retry only unresolved prefixes with a necessary roof clearance bound."""
import json
from trace import here, run, solver, game, read, ThreadPoolExecutor


def refine(r):
    lo, hi = r["first_loss"]
    if lo == hi:
        return r
    seed, _, base = read(r["index"], "nine")
    r["retry"] = []
    for t in range(lo, hi):
        old = next(c for c in r["checks"] if c["prefix"]==t)
        assert old["tests"][0][1] == "UNKNOWN"
        q = dict(old["query"], disable_roof=False, try_witness=True)
        answer = json.loads(run(["prlimit","--cpu=120:120","--",solver,"--offline-physical"],q))
        r["retry"].append(dict(prefix=t,query=q,**answer))
        status = answer["tests"][0][1]
        print(r["index"], t, answer["tests"], flush=True)
        if status == "FOUND":
            run([game,"--replay-finite-route"],dict(seed=seed,shorter=r["target"],
                prefix=[s["keys"] for s in base[:t]], suffix=answer["route"]))
            lo = t+1
        elif status == "PROVED-UNSAT":
            hi = t
            break
        else:
            assert status == "UNKNOWN"
    r["first_loss"] = [lo,hi]
    return r


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        records = list(pool.map(refine, json.loads((here/"trace.json").read_text())))
    (here/"refined.json").write_text(json.dumps(records,indent=2)+"\n")

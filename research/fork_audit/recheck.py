"""Recompute public optima without roof pruning. Include every eligible turn."""
from run import out, record, solver, run, public, verify, gzip, json, ThreadPoolExecutor

initial = {(r["index"],r["t"]):r for r in map(json.loads,gzip.open(out/"window.jsonl.gz"))}


def check(i):
    turns = record(i)["original"]
    rows = []
    for t,row in enumerate(turns):
        if row["g"]>6 or not row["hold"]:
            continue
        req = {k:row[k] for k in public}
        req["disable_roof"] = True
        def ask(**extra):
            reply = json.loads(run([solver,"--bounded-finish"],dict(req,**extra)))
            if reply["route"]:
                verify(i,turns,t,reply["route"])
            return reply
        best = ask()
        earlier = initial.get((i,t))
        cap = len(best["route"] or [])
        if earlier:
            assert cap == len(earlier["best"]["route"] or [])
        else:
            assert len(turns)-t==row["g"]==cap
        result = dict(index=i,t=t,best=best)
        if cap:
            forced = ask(force_first=row["path"],budget=6)
            result["forced"] = forced
            match = len(forced["route"] or [])==cap
            if earlier:
                assert match == bool(earlier["forced"]["route"])
            else:
                assert match
        rows.append(result)
    return rows


if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool, gzip.GzipFile(out/"recheck.jsonl.gz","wb",mtime=0) as f:
        for rows in pool.map(check,range(800)):
            for row in rows:
                f.write(json.dumps(row).encode()+b"\n")

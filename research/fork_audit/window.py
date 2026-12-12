"""No stream, seed or future observations are sent to bounded-finish."""
from run import out, forks, record, solver, run, public, verify, gzip, json, ThreadPoolExecutor


def solve(obs, action=None, cap=6):
    request = {k:obs[k] for k in public}
    assert len(request["q"])==5 and request["hold"] and set(request["deadline"])=={" "}
    if action is not None:
        request.update(force_first=action,budget=cap)
    return json.loads(run([solver,"--bounded-finish"],request))


def check(i):
    data = record(i)
    turns = data["original"]
    results = []
    for t,row in enumerate(turns):
        fork = forks.get(i)==t
        if row["g"]>6 or not row["hold"] or (not fork and len(turns)-t==row["g"]):
            continue
        best = solve(row)
        result = dict(index=i,t=t,best=best)
        cap = len(best["route"] or []) or 6
        if best["route"]:
            verify(i,turns,t,best["route"])
            assert cap<=len(turns)-t or any(r[1]=="UNKNOWN" for r in best["tests"])
            forced = solve(row,row["path"],cap)
            result["forced"] = forced
            if forced["route"]:
                verify(i,turns,t,forced["route"])
            if cap==len(turns)-t:
                assert forced["tests"][-1][1]!="PROVED-UNSAT"
        if fork:
            alt = data["improved"][t]
            assert all(alt[k]==row[k] for k in public)
            for tag,path in [("bc",row["path"]),("demo",alt["path"])]:
                proof = solve(row,path)
                result[tag] = proof
                if proof["route"]:
                    verify(i,turns,t,proof["route"])
        results.append(result)
    return results


if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool, gzip.GzipFile(out/"window.jsonl.gz","wb",mtime=0) as f:
        for i,rows in enumerate(pool.map(check,range(800))):
            for r in rows:
                f.write(json.dumps(r).encode()+b"\n")
            if i%50==0:
                print(i,flush=True)

"""Index replayed witnesses, then bound the optimum on the realized stream offline."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from batch import out,raw,research,bins,load,execute,verify,panel

def unpack(data):
    h,*rows,e=map(json.loads,data.splitlines())
    return h,rows,e

def stream(rows):
    first=rows[0]
    seq=[first["cur"],*first["q"]]
    for before,after in zip(rows,rows[1:]):
        draws=1+int(before["hold"] is None and before["path"].startswith("[Hold"))
        assert [before["cur"],*before["q"]][draws:]==[after["cur"],*after["q"]][:-draws]
        seq.extend(after["q"][-draws:])
    return seq

def index(task):
    name,seed,k,_=task
    info=json.loads((raw/f"{name}.result").read_text())
    opener=json.loads((raw/f"{name}.openings").read_text())
    base=research/info["base_file"]
    files=[base,*(raw/f"{name}.{arm}.gz" for arm in ("visible-base","visible-debt","formal-finish",
           "visible-base-finish","visible-debt-finish","best-opening") if (raw/f"{name}.{arm}.gz").exists())]
    candidates=[]
    for f in files:
        data=load(f)
        end=verify(data)
        if end["status"]=="finish": candidates.append((end["pieces"],f))
    n,path=min(candidates,key=lambda x:x[0])
    _,rows,_=unpack(load(path))
    _,base_rows,_=unpack(load(base))
    assert all(rows[k][v]==base_rows[k][v] for v in ("cur","q","hold","rows","deadline","g"))
    seq=stream(rows[k:])
    baseline_seq=stream(base_rows[k:])
    common=min(len(seq),len(baseline_seq))
    assert seq[:common]==baseline_seq[:common]
    first_diff=next((i for i,(a,b) in enumerate(zip(rows[k:],base_rows[k:]),1) if a["path"]!=b["path"]),None)
    request=dict(rows=rows[k]["rows"],hold=rows[k]["hold"],stream=seq,witness=n)
    data,_=execute([bins/"known_window","--offline-lower"],json.dumps(request).encode(),cap=120)
    cert=json.loads(data)
    if n < info["base"] and cert["lower"] == n-1 and cert["tests"][-1][1] == "UNKNOWN":
        first=cert
        request["limit"]=8_000_000
        data,_=execute([bins/"known_window","--offline-lower"],json.dumps(request).encode(),cap=120)
        cert=json.loads(data)
        cert["initial"]=first
    assert 9<=cert["lower"]<=n
    (raw/f"{name}.lower").write_text(json.dumps(cert)+"\n")
    return dict(case=name,seed=seed,prefix=k,baseline=info["base"],best=n,saved=info["base"]-n,
                first_input_difference=first_diff,lower=cert["lower"],proven_minimal=n==cert["lower"],
                openings=len(opener["locks"]),baseline_file=str(base.relative_to(research)),
                best_file=str(path.relative_to(research)))

if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(index,panel()))
    with (out/"index.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)
    answers=[]
    for row in rows:
        if row["saved"]<=0: continue
        _,moves,_=unpack(load(research/row["best_file"]))
        answers.append(dict(case=row["case"],seed=row["seed"],baseline=row["baseline"],best=row["best"],
                    min_proved=row["proven_minimal"],setup=[r["path"] for r in moves[:row["prefix"]]],
                    locks=[dict(piece=r["cur"],hold=r["hold"],next5=r["q"],garbage_before=r["g"],inputs=r["path"])
                           for r in moves[row["prefix"]:]]))
    (out/"shorter_answers.json").write_text(json.dumps(answers,indent=2)+"\n")
    print(len(rows),sum(x["saved"]>0 for x in rows),sum(x["proven_minimal"] for x in rows),flush=True)

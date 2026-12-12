"""Build a route-level training file. Outcome and certificate data stay outside observations."""
import csv
import gzip
import json
import sys
from collections import Counter
import subprocess

from mine import out, source, game, run, public
sys.path.insert(0,str(out.parent/"actual_moves"))
from audit import history, seed as old_seed

def replay(seed, turns):
    header = dict(args=[seed,"9","0","formal","base"])
    end = dict(status="finish",cleared=9,pieces=len(turns))
    raw = b"\n".join(json.dumps(x).encode() for x in [header,*turns,end])
    result = subprocess.check_output([game,"--training-replay"],input=raw)
    after = list(map(json.loads,result.splitlines()))
    stream = list(history(turns))[-1]
    steps = []
    for t,(row,state) in enumerate(zip(turns,after,strict=True)):
        assert row["turn"]==t and row["g"]-state["digs"]==state["after_g"]
        cells = state["cells"]
        assert len(set(map(tuple,cells)))==4
        expected = (row["hold"] or row["q"][0]) if state["swap"] else row["cur"]
        assert state["piece"]==expected
        # Verify the footprint and row clear independently for visible locks.
        if max(y for y,x in cells)<20 and set(row["deadline"])=={" "}:
            rows = list(row["rows"])
            for y,x in cells:
                assert 0<=x<10 and y>=0 and not rows[y] & (1<<x)
                rows[y] |= 1<<x
            assert rows.count(1023)==state["lines"]
            assert rows[:row["g"]].count(1023)==state["digs"]
            assert [v for v in rows if v!=1023]+[0]*state["lines"]==state["after_rows"]
        if t+1<len(turns):
            for key in ("rows","deadline","hold","g"):
                assert state["after_"+key]==turns[t+1][key]
        obs = {k:row[k] for k in (*public,"mask","draws")}
        step = dict(obs=obs,keys=row["path"],**state)
        if "after_hold" in row:
            reveal = row["after_hold"]
            assert row["hold"] is None and state["swap"]
            bit = 1 << "IOTSZJL".index(reveal["q"][-1])
            assert bit & row["mask"] and reveal["mask"]==((row["mask"] ^ bit) or 127)
            step["placement_obs"] = dict(obs,cur=reveal["cur"],hold=row["cur"],
                q=reveal["q"],mask=reveal["mask"],draws=row["draws"]+1)
        steps.append(step)
    assert steps[-1]["after_g"]==0
    return stream,steps

def check(i, physical):
    record = json.loads(gzip.decompress((out/"raw"/f"{i:04}.gz").read_bytes()))
    seed = source(i)
    assert record["seed"]==seed and record["index"]==i
    base = record["original"]
    stream,original = replay(seed,base)
    best = original
    size = len(base)
    for change in record["changes"]:
        mode,*branch = change["method"]
        if mode=="visible":
            t,n = branch
            obs = {k:base[t][k] for k in public}
            options = json.loads(run([game,"--opening-locks"],obs))
            assert change["paths"][:t+1]==[x["path"] for x in base[:t]]+[options[n]["path"]]
        else:
            assert mode=="preview512"
        actions = change["paths"]
        assert len(actions)<size
        size = len(actions)
        run([game,"--replay-finite-route"],dict(seed=seed,prefix=[],suffix=actions,shorter=size))
    if record["improved"]:
        turns = record["improved"]
        assert [x["path"] for x in turns]==record["changes"][-1]["paths"]
        second,best = replay(seed,turns)
        assert stream.startswith(second) or second.startswith(stream)
        assert original[0]["obs"]==best[0]["obs"]
    lower = record["proof"]["lower"]
    if i in physical:
        branch = physical[i]
        assert record["proof"]["tests"][-1][1] == "RELAXED-POSSIBLE"
        assert branch["cap"] == lower == branch["tests"][0][0]
        if branch["tests"][0][1] == "PROVED-UNSAT":
            lower += 1
    assert lower<=size==len(best)==record["proof"]["witness"]
    assert size==min([len(base)]+[n for _,n in record["attempts"] if n])
    info = dict(index=i,base=len(base),best=size,saved=len(base)-size,lower=lower,
                certified=lower==size,attempts=len(record["attempts"]),cpu_s=round(record["total_s"],4))
    return info,best,original

def export(count):
    sources = {int(source(i)) for i in range(count)}
    assert len(sources)==count
    previous = {old_seed(split,i) for split,n in [("train",300),("dev",12),("final",200)]
                for i in range(n)}
    for path in (out.parent/"real_preview"/"fresh").glob("*-formal.gz"):
        with gzip.open(path) as f:
            previous.add(int(json.loads(next(f))["args"][0]))
    assert sources.isdisjoint(previous)
    cert_file = out/"offline.json"
    physical = {r["index"]:r for r in json.loads(cert_file.read_text())} if cert_file.exists() else {}
    table,train,controls = [],[],[]
    seen = set()
    for i in range(count):
        info,best,original = check(i, physical)
        key = json.dumps(best[0]["obs"],sort_keys=True)
        assert key not in seen
        seen.add(key)
        table.append(info)
        if info["saved"] or info["certified"]:
            train.append(dict(index=i,pieces=info["best"],certified=info["certified"],steps=best))
        if info["saved"]:
            controls.append(dict(index=i,pieces=info["base"],steps=original))
    for stem,rows in [("routes",train),("originals",controls)]:
        data = b"".join(json.dumps(r,separators=(",",":")).encode()+b"\n" for r in rows)
        (out/f"{stem}.jsonl.gz").write_bytes(gzip.compress(data,mtime=0))
    with (out/"index.csv").open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(table[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    print("games",len(table),"train",len(train),"locks",sum(r["pieces"] for r in train))
    print("improved",len(controls),"optimal",sum(r["certified"] for r in train))
    print("saved / certified",Counter((r["saved"],r["certified"]) for r in table))
    print({k:sum(r[k] for r in table) for k in ("base","best","attempts","cpu_s")})

if __name__=="__main__":
    export(int(sys.argv[2]) if len(sys.argv)>2 else 800)

"""Audit all frozen training rollouts against the stored formal and demo games."""
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter

from recall import panel, bank, out
from forks import action, routes
sys.path.insert(0, str(bank))
from export import replay, source


def prefix(a,b):
    return next((j for j,(x,y) in enumerate(zip(a,b)) if action(x)!=action(y)),
                min(len(a),len(b)))


def audit(dest, model, expected):
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    assert digest == expected
    examples = routes("routes")
    forks = {r["index"]:r for r in json.loads((out/"forks.json").read_text())}
    assert examples.keys()==panel().keys()=={int(p.stem) for p in dest.glob("*.gz")}
    for i, meta in panel().items():
        seed = source(i)
        saved = json.load(gzip.open(bank/"raw"/f"{i:04}.gz"))
        assert saved["seed"]==seed
        original_stream, orig = replay(seed,saved["original"])
        example = examples[i]
        with gzip.open(dest/f"{i:04}.gz") as f:
            header,*turns,end = map(json.loads,f)
        assert header["args"][:5]==[seed,"9","0","formal","trained"]
        assert header["sha256"]==digest
        assert end==dict(status="finish",cleared=9,pieces=len(turns))
        stream, new = replay(seed,turns)
        assert stream.startswith(original_stream) or original_stream.startswith(stream)
        assert orig[0]["obs"]==new[0]["obs"]==example[0]["obs"]
        a,b,c = len(orig),len(new),len(example)
        assert (a,c)==(int(meta["base"]),int(meta["best"]))
        assert b>=int(meta["lower"])
        old_prefix = prefix(orig,new)
        demo_prefix = prefix(example,new)
        t = prefix(orig,example)
        fork = "control"
        if c<a:
            assert forks[i]["turn"]==t+1
            fork = ("earlier" if demo_prefix<t else "demo" if demo_prefix>t
                    else "base" if old_prefix>t else "other")
        yield dict(index=i,base=a,trained=b,demo=c,saved=a-b,certified=meta["certified"],
                   same_base=old_prefix==a==b,same_demo=demo_prefix==b==c,
                   demo_prefix=demo_prefix,base_prefix=old_prefix,fork=fork,
                   cpu_s=header["cpu_s"],nodes=sum(row["nodes"] for row in turns))


def stats(rows):
    d = [r["saved"] for r in rows]
    return dict(n=len(rows),wins=sum(x>0 for x in d),ties=d.count(0),losses=sum(x<0 for x in d),
                savings=sum(d),gain=sum(max(x,0) for x in d),cost=sum(max(-x,0) for x in d),
                hit=sum(r["trained"]==r["demo"] for r in rows),
                better=sum(r["trained"]<r["demo"] for r in rows),
                changes=dict(sorted(Counter(d).items())),forks=Counter(r["fork"] for r in rows),
                **{key:sum(r[key] for r in rows) for key in
                   ("base","trained","demo","same_base","same_demo","cpu_s","nodes")})


def summarize(folder, model, expected):
    dest = folder/"recall"
    rows = list(audit(dest, model, expected))
    with (folder/"recall.csv").open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    improved = [r for r in rows if r["base"]>r["demo"]]
    groups = dict(all=rows,improved=improved,control=[r for r in rows if r not in improved],
                  shortest=[r for r in improved if r["certified"]=="True"])
    updates = []
    for r in improved:
        if r["trained"] >= r["demo"]:
            continue
        i = r["index"]
        with gzip.open(dest/f"{i:04}.gz") as f:
            _, *turns, end = map(json.loads, f)
        _, steps = replay(source(i), turns)
        lower = int(panel()[i]["lower"])
        updates.append(dict(index=i, pieces=len(steps), certified=len(steps)==lower, steps=steps))
    data = b"".join(json.dumps(r,separators=(",",":")).encode()+b"\n" for r in updates)
    (folder/"upgrades.jsonl.gz").write_bytes(gzip.compress(data,mtime=0))
    report = {name: stats(group) for name,group in groups.items()}
    (folder/"recall.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report)


if __name__=="__main__":
    if sys.argv[2:] == ["v2"]:
        folder = out/"v2"
        summarize(folder, folder/"route-v2.txt", json.loads((folder/"fit.json").read_text())["sha256"])
    else:
        summarize(out, out/"route-v1.txt", json.loads((out/"evaluation.json").read_text())["hash"])

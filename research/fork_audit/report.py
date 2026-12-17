"""Merge witnesses conservatively. No route from the offline oracle enters training."""
import csv
from collections import Counter
from run import out, bank, record, verify, forks, json, gzip
from export import replay

fit = out.parent/"route_fit"


def read(name):
    with gzip.open(out/(name+".jsonl.gz")) as f:
        return list(map(json.loads,f))


def table(name):
    with (fit/name).open() as f:
        return {int(x["index"]):x for x in csv.DictReader(f)}


def summarize():
    meta = table("../route_bank/index.csv")
    ties = {r["index"]:r for r in read("ties")}
    versions = {"v1":table("recall.csv"),"v2":table("v2/recall.csv")}
    rerun = {r["index"]:r["tests"][0][1] for r in json.loads((out/"without-roof.json").read_text())}
    rows = []
    for i,t in sorted(forks.items()):
        data = record(i)
        old = data["original"]
        best = data["improved"]
        cert = json.loads((out/"fixed"/f"{i:04}.json").read_text())
        cap,status,_,_ = cert["tests"][0]
        assert cert["index"]==i and cert["fixed"]==t+1 and cert["target"]==len(best)==cap+t+1
        assert (i in rerun)==(status=="PROVED-UNSAT")
        _,orig = replay(data["seed"],old)
        _,demo = replay(data["seed"],best)
        def key(s):
            return s["swap"],s["after_rows"],s["after_g"]
        assert next(j for j,(a,b) in enumerate(zip(orig,demo)) if key(a)!=key(b))==t
        assert orig[t]["obs"]==demo[t]["obs"]
        options = {}
        if status=="FOUND":
            verify(i,old,t+1,cert["route"])
            options["offline"] = t+1+len(cert["route"])
        if i in ties:
            assert t==0 and ties[i]["turns"][0]["path"]==old[0]["path"]
            replay(data["seed"],ties[i]["turns"])
            options["visible"] = len(ties[i]["turns"])
        info = {}
        for arm,results in versions.items():
            x = results[i]
            info[arm] = x["fork"]
            if x["fork"]=="base" and int(x["trained"])<=len(best):
                path = fit/("v2" if arm=="v2" else "")/"recall"/f"{i:04}.gz"
                _,*turns,end = map(json.loads,gzip.open(path))
                _,steps = replay(data["seed"],turns)
                assert list(map(key,steps[:t+1]))==list(map(key,orig[:t+1]))
                options[arm] = len(steps)
        if options:
            assert status!="PROVED-UNSAT"
            assert int(meta[i]["lower"])<=min(options.values())<=len(best)
        label = "match" if options else "excluded" if status=="PROVED-UNSAT" else "unknown"
        rows.append(dict(index=i,turn=t+1,remaining=old[t]["g"],certified=meta[i]["certified"],
                         target=len(best),status=status,recheck=rerun.get(i,""),label=label,
                         witnesses=" ".join(options),best_fixed=min(options.values(),default=""),**info))
    with (out/"index.csv").open("w") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    public = read("recheck")
    assert all("UNKNOWN" not in str(r) for r in public)
    viable = [r for r in public if r["best"]["route"]]
    mistakes = [r for r in viable if len(r["best"]["route"])!=len(r["forced"]["route"] or [])]
    report = dict(rechecked=Counter(rerun.values()),queries=len(public),found=len(viable),
                  games=len(set(r["index"] for r in public)),mistakes=[[r["index"],r["t"]+1] for r in mistakes],
                  public_cpu_s=sum(r["best"]["cpu_us"]+r.get("forced",{}).get("cpu_us",0) for r in public)/1e6,
                  fixed_cpu_s=sum(json.loads(p.read_text())["cpu_us"] for p in (out/"fixed").glob("*.json"))/1e6)
    for label in ("match","excluded","unknown"):
        g = [r for r in rows if r["label"]==label]
        report[label] = dict(count=len(g),certified=sum(r["certified"]=="True" for r in g),
                             shorter=sum(bool(r["best_fixed"]) and r["best_fixed"]<r["target"] for r in g),
                             **{arm:Counter(r[arm] for r in g) for arm in versions})
    print(report)
    (out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    summarize()

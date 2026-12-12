"""Paired cell conservation. A normal line consumes ten cells."""
from games import DATA,ex,json,sys


def ledger(path):
    rows=ex.load(DATA/(path+".jsonl.gz"))
    ref={g["seed"]:g for g in rows if g["arm"]=="base"}
    out={}
    for g in rows:
        if g["arm"]=="base":
            continue
        b=ref[g["seed"]]
        assert g["finish"]==b["finish"]=="finished"
        d=out.setdefault(g["arm"],dict(locks=0,normal=0,residue=0,first_dug=0,first_hold=0))
        def normal(game):
            return sum(t["lines"]-t["dug"] for t in game["turns"])
        locks=len(g["turns"])-len(b["turns"])
        lines=normal(g)-normal(b)
        left=g["turns"][-1]["ordinary_cells_after"]-b["turns"][-1]["ordinary_cells_after"]
        assert 4*locks==10*lines+left
        d["locks"]+=locks
        d["normal"]+=lines
        d["residue"]+=left
        for u,v in zip(g["turns"],b["turns"]):
            if u["inputs"]!=v["inputs"]:
                assert u["before"]==v["before"]
                d["first_dug"]+=u["dug"]-v["dug"]
                d["first_hold"]+=int("Hold" in u["inputs"])-int("Hold" in v["inputs"])
                break
    return out


if __name__=="__main__":
    report={k:ledger(k) for k in ("games","pure")}
    print(report)
    if sys.argv[1]=="audit":
        assert json.loads((DATA/"ledger.json").read_text())==report
    else:
        ex.save(DATA/"ledger.json",report)

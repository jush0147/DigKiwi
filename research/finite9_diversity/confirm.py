"""Independent source replication. No retuning after the first 40 cases."""
from analyze import paired, summarize, entry, DATA, ex, json, sys
from collect9 import DEV,TEST,audit,trajectory_queue
from replay import paired_games

CASES=[(t,s+i) for i in range(32) for t,s in (("fresh9",12306231011),("cap9",12361593001))]


def main(scratch):
    assert not {s for _,s in CASES}&{s for _,s in DEV+TEST}
    rule=json.loads((DATA/"frozen.json").read_text())["rule"]
    assert rule=={"empty":"known80","stack":"two"}
    rows,jobs=paired_games(scratch,"confirm",CASES,rule)
    for r,job in zip(rows,jobs,strict=True):
        assert (r["task"],r["seed"],r["variant"])==job
        audit(dict(r,variant=rule[entry(r)] if job[2]=="entrance" else "base"))
        if job[2]=="base":
            base=r
            stream=trajectory_queue(r["turns"])
        assert [u["inputs"] for u in r["roll_in"]]==[u["inputs"] for u in base["roll_in"]]
        assert base["turns"][0]["before"]==r["turns"][0]["before"]
        for i,c in trajectory_queue(r["turns"]).items():
            assert stream.setdefault(i,c)==c
    report={}
    for key,group in [("replication",rows),("pooled",ex.load(DATA/"native.jsonl.gz")+rows)]:
        b,e=group[::2],group[1::2]
        result=dict(base=summarize(b),entrance=summarize(e),comparison=paired(e,b))
        for a,v in (("base",b),("entrance",e)):
            result[a]["by_start"]={k:summarize([r for r in v if entry(r)==k]) for k in rule}
        print(key, result["base"]["avg"],result["entrance"]["avg"], result["comparison"]["ci"],
              result["comparison"]["cpu_ratio"],result["comparison"]["paired"])
        report[key]=result
    if scratch=="audit":
        assert json.loads((DATA/"confirm.json").read_text())==json.loads(json.dumps(report))
    else:
        ex.save(DATA/"confirm.json",report)

if __name__=="__main__":
    main(sys.argv[1])

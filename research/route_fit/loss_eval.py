"""Matched complete races, post-hoc common-board checks and historical controls."""
import gzip
import hashlib
import json
import multi_run as multi
import reg_run as reg
from multi_eval import check_sources,evaluate,compare
from multi_scores import run
from reg_stages import main as stages
from loss_run import n_test,folder,weights,key


def history():
    base,joint = [],[]
    seen = set()
    digest = hashlib.sha256(weights["joint"].read_bytes()).hexdigest()
    for root,n,label in ((multi.folder,multi.n_test,"small"),(reg.folder,reg.n_test,"small"),
                         (folder,n_test,"joint")):
        for i in range(n):
            for name,group in (("base",base),(label,joint)):
                with gzip.open(root/"test"/f"{i:03}-{name}.gz") as f:
                    meta,*steps,end = map(json.loads,f)
                assert end["pieces"]==len(steps)
                if name=="base":
                    k = meta["args"][0]
                    assert k not in seen
                    seen.add(k)
                else:
                    assert meta["args"][0]==k and meta["sha256"]==digest
                group.append(dict(cpu=meta["cpu_s"],cost=len(steps) if end["status"]=="finish" else 49,
                                  paths=[r["path"] for r in steps]))
    report = compare(joint,base)
    report.pop("delta")
    for arm,g in (("base",base),("joint",joint)):
        report[arm] = dict(n=len(g),total=sum(r["cost"] for r in g),
                           le12=sum(r["cost"]<=12 for r in g),le13=sum(r["cost"]<=13 for r in g))
    print(report)
    (folder/"history.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    check_sources(key,folder,n_test,len(weights))
    test = {key(i) for i in range(n_test)}
    for batch in (multi,reg):
        assert test.isdisjoint(batch.key(i,True) for i in range(batch.n_test))
    fit = json.loads((folder/"fit.json").read_text())
    for arm,path in weights.items():
        if path:
            assert hashlib.sha256(path.read_bytes()).hexdigest()==fit[arm]["sha256"]
    pairs = (("imitate","joint"),("cost","joint"),("cost","imitate"),
             ("joint","base"),("imitate","base"),("cost","base"))
    result = evaluate("test",range(n_test),{},key,folder,weights,pairs)
    (folder/"evaluation.json").write_text(json.dumps(result,indent=2)+"\n")
    for name,stats in result.items():
        print(name,{k:v for k,v in stats.items() if k!="delta"},flush=True)
    history()
    run(n_test,folder,weights,key,pairs)
    stages(folder,n_test,weights,key,("imitate","cost"))

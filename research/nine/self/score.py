"""Paired test with both generations crossed with two search budgets."""
import hashlib
import json
from play import folder,n_test,weights,key
import multi_run,reg_run,loss_run
from multi_eval import check_sources,evaluate
from learn import separate

pairs = (("student","nine"),("deep","prior_deep"),("student","base"),("deep","base"),
         ("nine","base"),("prior_deep","base"),("deep","student"),("prior_deep","nine"))

if __name__=="__main__":
    separate()
    check_sources(key,folder,n_test,len(weights))
    test = {key(i) for i in range(n_test)}
    for panel in (multi_run,reg_run,loss_run):
        assert test.isdisjoint(panel.key(i,True) for i in range(panel.n_test))
    for path in set(weights.values())-{None}:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads((path.parent/"fit.json").read_text())["sha256"]
    report = evaluate("test",range(n_test),{},key,folder,weights,pairs)
    for a in weights:
        row = report[a]
        row["seconds_per_game"] = row["cpu_s"]/n_test
        row["seconds_per_lock"] = row["cpu_s"]/(row["total"]-row["failures"])
        d = row["distribution"]
        row["within12"] = sum(d[i] for i in d if i<=12)
        row["within13"] = sum(d[i] for i in d if i<=13)
        row["over16"] = sum(d[i] for i in d if i>=17)
    (folder/"results.json").write_text(json.dumps(report,indent=2)+"\n")
    for a,r in report.items():
        print(a,{k:v for k,v in r.items() if k not in ("delta","distribution","cpu_interval")})

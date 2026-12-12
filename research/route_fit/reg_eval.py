"""Verify fresh games independently of fold selection."""
import hashlib
import json
from multi_eval import check_sources,evaluate
from multi_run import key as prior_key,n_test as prior_n
from multi_scores import run
from reg_run import n_test,folder,weights,key

if __name__=="__main__":
    check_sources(key,folder,n_test,len(weights))
    assert {key(i) for i in range(n_test)}.isdisjoint(prior_key(i,True) for i in range(prior_n))
    fit = json.loads((folder/"cv.json").read_text())
    for arm,record in (("small","control"),("selected","selected")):
        assert hashlib.sha256(weights[arm].read_bytes()).hexdigest()==fit[record]["sha256"]
    pairs = (("selected","small"),("selected","base"),("small","base"))
    result = evaluate("test",range(n_test),{},key,folder,weights,pairs)
    (folder/"evaluation.json").write_text(json.dumps(result,indent=2)+"\n")
    for name,stats in result.items():
        print(name,{k:v for k,v in stats.items() if k!="delta"})
    run(n_test,folder,weights,key,pairs)

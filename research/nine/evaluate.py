"""Run after all 20 shards. Check panel isolation and replay each arm."""
import gzip
import hashlib
import json
from races import folder,n_test,weights,key
from multi_eval import check_sources,evaluate
import multi_run,reg_run,loss_run


if __name__=="__main__":
    check_sources(key,folder,n_test,len(weights))
    test = {key(i) for i in range(n_test)}
    assert "219017" not in test
    for panel in (multi_run,reg_run,loss_run):
        assert test.isdisjoint(panel.key(i,True) for i in range(panel.n_test))
    assert hashlib.sha256(weights["nine"].read_bytes()).hexdigest()==json.loads((folder/"fit.json").read_text())["sha256"]
    result = evaluate("test",range(n_test),{},key,folder,weights,(("nine","base"),))
    for arm in weights:
        row = result[arm]
        for cap in (12,13):
            row[f"within_{cap}"] = sum(n for score,n in row["distribution"].items() if score<=cap)
        row["cpu_per_game"] = row["cpu_s"]/n_test
        row["cpu_per_lock"] = row["cpu_s"]/(row["total"]-row["failures"])
    # Post-hoc control for board difficulty on fully identical trajectories.
    same = []
    for i in range(n_test):
        games = [list(map(json.loads,gzip.open(folder/"test"/f"{i:03}-{a}.gz"))) for a in weights]
        if [t["path"] for t in games[0][1:-1]]==[t["path"] for t in games[1][1:-1]]:
            same.append(games)
    result["matched_paths"] = {a:dict(n=len(same),cpu_s=sum(g[j][0]["cpu_s"] for g in same),
        nodes=sum(t["nodes"] for g in same for t in g[j][1:-1])) for j,a in enumerate(weights)}
    (folder/"evaluation.json").write_text(json.dumps(result,indent=2)+"\n")
    for arm,row in result.items():
        print(arm,{k:v for k,v in row.items() if k!="delta"})

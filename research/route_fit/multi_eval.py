"""Replay complete games, verify sources and compute matched comparisons."""
import csv
import gzip
import hashlib
import json
import subprocess
from collections import Counter
from statistics import mean,median

from multi_run import groups,weights,key,n_test,folder,out
from pair_eval import compare,old_seed,seed,source_key,replay,source,history,binary
from forks import action
from multi_fit import corpus


def check_sources(key=key,folder=folder,n_test=n_test,arms=4):
    test = {key(i,True) for i in range(n_test)}
    assert len(test)==n_test
    assert test.isdisjoint(source(i) for i in range(800))
    assert test.isdisjoint(seed(i) for i in range(64))
    assert test.isdisjoint(source_key(i,True) for i in range(64))
    for split,n in (("train",300),("dev",12),("final",200)):
        assert test.isdisjoint(str(old_seed(split,i)) for i in range(n))
    for path in (out.parent/"real_preview/fresh").glob("*.gz"):
        with gzip.open(path) as f:
            assert json.loads(next(f))["args"][0] not in test
    assert len(list((folder/"test").glob("*.gz")))==arms*n_test


def check_multi():
    check_sources()
    assert len(list((folder/"recall").glob("*.gz")))==240


def read(i,arm,test,key=key,folder=folder,weights=weights):
    k = key(i,test)
    file = folder/("test" if test else "recall")/f"{i:03}-{arm}.gz"
    cpu = None
    if not test and arm=="base":
        data = json.load(gzip.open(out.parent/"route_bank/raw"/f"{i:04}.gz"))
        assert data["seed"]==k
        turns = data["original"]
        finished = True
    else:
        if not test and arm=="v1":
            file = out/"recall"/f"{i:04}.gz"
        raw = gzip.decompress(file.read_bytes())
        meta,*turns,end = map(json.loads,raw.splitlines())
        assert meta["args"][:5]==[k,"9","0","formal",{"base":"base","nine":"nine","student":"nine","deep":"deep","prior_deep":"deep"}.get(arm,"trained")]
        if arm!="base":
            assert meta["sha256"]==hashlib.sha256(weights[arm].read_bytes()).hexdigest()
        assert end["pieces"]==len(turns)
        finished = end["status"]=="finish"
        if not finished:
            assert end["status"]=="cap"
            subprocess.run([binary,"--replay-cap"],input=raw,check=True)
        if test:
            cpu = meta["cpu_s"]
    if finished:
        stream,steps = replay(k,turns)
    else:
        stream,steps = list(history(turns))[-1],[]
    return dict(cost=len(steps) if finished else 49,stream=stream,opening=turns[0]["rows"],
                cpu=cpu,nodes=sum(t["nodes"] for t in turns),paths=[t["path"] for t in turns],
                actions=list(map(action,steps)))


comparisons = (("small","v1"),("wide","small"),("wide","base"),("small","base"),("v1","base"))


def evaluate(group,ids,demos,key=key,folder=folder,weights=weights,pairs=comparisons):
    test = group=="test"
    games = {arm:[read(i,arm,test,key,folder,weights) for i in ids] for arm in weights}
    for same in zip(*games.values()):
        longest = max((g["stream"] for g in same),key=len)
        assert all(g["opening"]==same[0]["opening"] and longest.startswith(g["stream"]) for g in same)
    result = {}
    for name,rows in games.items():
        scores = [r["cost"] for r in rows]
        stats = dict(total=sum(scores),mean=mean(scores),median=median(scores),failures=scores.count(49),
                     distribution=dict(sorted(Counter(scores).items())))
        if test:
            stats.update(cpu_s=sum(r["cpu"] for r in rows),nodes=sum(r["nodes"] for r in rows))
        else:
            stats.update(at_least_as_short=sum(r["cost"]<=len(demos[i][0]) for i,r in zip(ids,rows)),
                         copied=sum(r["actions"] in demos[i] for i,r in zip(ids,rows)))
        result[name] = stats
    if test:
        for a,b in pairs:
            pair = compare(games[a],games[b])
            pair["same_locks"] = sum(x["actions"]==y["actions"] for x,y in zip(games[a],games[b]))
            result[a+"_vs_"+b] = pair
    with (folder/(group+".csv")).open("w") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["index",*weights]+([] if test else ["target"]))
        for j,i in enumerate(ids):
            writer.writerow([i,*(games[a][j]["cost"] for a in weights)]+([] if test else [len(demos[i][0])]))
    return result


if __name__=="__main__":
    check_multi()
    demos = {}
    for r in corpus():
        demos.setdefault(r["index"],[]).append(list(map(action,r["steps"])))
    tied,control = groups()
    result = {name:evaluate(name,ids,demos) for name,ids in
              (("test",range(n_test)),("tied",tied),("control",control))}
    (folder/"evaluation.json").write_text(json.dumps(result,indent=2)+"\n")
    for group,table in result.items():
        for arm,row in table.items():
            print(group,arm,{k:v for k,v in row.items() if k not in ("distribution","delta")})

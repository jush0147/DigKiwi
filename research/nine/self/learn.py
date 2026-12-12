"""Merge only distinct shortest complete demonstrations. Test labels never accessed."""
import gzip
import json
import hashlib
from collections import Counter
from play import folder,train,key,n_train,n_test
import races
import train as model
from export import replay,source


def separate():
    new = {key(i,test) for test,n in [(True,n_test),(False,n_train)] for i in range(n)}
    assert len(new)==n_test+n_train
    assert new.isdisjoint(source(i) for i in range(800))
    assert new.isdisjoint(races.key(i) for i in range(races.n_test))
    assert new.isdisjoint({"219017","219018"})


def collect():
    separate()
    assert len(list((folder/"train").glob("*.gz")))==3*n_train
    digest = hashlib.sha256(train["nine"].read_bytes()).hexdigest()
    cpu = Counter()
    rows,extra = [],[]
    for i in range(n_train):
        k = key(i,False)
        games,streams = {},[]
        for arm in train:
            meta,*turns,end = map(json.loads,gzip.open(folder/"train"/f"{i:03}-{arm}.gz"))
            assert meta["args"][:5]==[k,"9","0","formal",arm] and meta["sha256"]==digest
            assert end["status"]=="finish" and end["pieces"]==len(turns)
            stream,steps = replay(k,turns)
            streams.append(stream)
            games[arm] = steps
            cpu[arm] += meta["cpu_s"]
        assert all(max(streams,key=len).startswith(s) for s in streams)
        assert all(s[0]["obs"]==games["nine"][0]["obs"] for s in games.values())
        counts = {a:len(s) for a,s in games.items()}
        best = min(counts.values())
        seen,kept = set(),[]
        for arm,steps in games.items():
            signature = tuple((s["swap"],tuple(s["after_rows"]),s["after_g"]) for s in steps)
            if len(steps)==best and signature not in seen:
                seen.add(signature)
                kept.append(arm)
                extra.append(dict(index=1000+i,steps=steps,pieces=best))
        rows.append(dict(index=i,**counts,best=best,saved=counts["nine"]-best,kept=kept))
    summary = dict(cpu_s=cpu,totals={a:sum(r[a] for r in rows) for a in (*train,"best")},
                   savings=Counter(r["saved"] for r in rows),routes=len(extra))
    print(summary,flush=True)
    (folder/"selection.json").write_text(json.dumps(dict(**summary,rows=rows),indent=2)+"\n")
    return extra


if __name__=="__main__":
    model.main(collect(),folder)

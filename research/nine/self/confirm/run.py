"""One locked comparison, on a fresh panel after the five-way screen."""
import hashlib
import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent))
import play
from play import race

weights = {a:play.weights[a] for a in ("base","prior_deep")}
n = 160


def key(i,test=True):
    assert test
    return str(int.from_bytes(hashlib.sha256(f"digkiwi/nine-deep/confirm-v1/{i}".encode()).digest()[:8],"big"))


def game(i):
    arms = list(weights)
    for a in (arms if i%2==0 else arms[::-1]):
        race(folder/"test"/f"{i:03}-{a}.gz",key(i),"base" if a=="base" else "deep",weights[a])


if __name__=="__main__":
    path = weights["prior_deep"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads((path.parent/"fit.json").read_text())["sha256"]
    if len(sys.argv)==3:
        shard = int(sys.argv[2])
        assert 0<=shard<20
        (folder/"test").mkdir(exist_ok=True)
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(game,range(8*shard,8*(shard+1))))
    else:
        from multi_eval import check_sources,evaluate
        from learn import separate
        import races,multi_run,loss_run,reg_run
        separate()
        check_sources(key,folder,n,2)
        test = {key(i) for i in range(n)}
        for panel in (play,races,multi_run,reg_run,loss_run):
            assert test.isdisjoint(panel.key(i,True) for i in range(panel.n_test))
        assert test.isdisjoint(play.key(i,False) for i in range(play.n_train))
        assert test.isdisjoint({"219017","219018"})
        result = evaluate("test",range(n),{},key,folder,weights,(("prior_deep","base"),))
        for a in weights:
            r = result[a]
            r["cpu_per_game"] = r["cpu_s"]/n
            r["cpu_per_lock"] = r["cpu_s"]/(r["total"]-r["failures"])
            for cap in (12,13,16):
                r[f"within_{cap}"] = sum(v for k,v in r["distribution"].items() if k<=cap)
        (folder/"results.json").write_text(json.dumps(result,indent=2)+"\n")
        for a,r in result.items():
            print(a,{k:v for k,v in r.items() if k!="delta"})

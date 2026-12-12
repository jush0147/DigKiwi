"""Exploratory retry. A new first move requires rechecking every suffix."""
import two
from two import DATA, HERE, ex, select, search, suffixes, json, gzip, sys
from geometry import solve


def retry(g,r,checker):
    o=g["turns"][r["prefix"]]["before"]
    worlds=suffixes(o)
    assert r["seed"]==g["seed"]
    tree=select(r["free"]["routes"])
    attempts=[]
    if r["hi"]==r["n"] and 0<len(tree)<len(worlds):
        for s in [s for s in worlds if s not in tree][:3]:
            def realize(obs,path):
                return checker.call(visible=obs,scenario=s,targets=path)
            alt=solve(o,realize,scenario=s)
            attempt=dict(suffix=s,scalar=alt)
            attempts.append(attempt)
            if alt["status"]!="MATCH":
                continue
            forced=search(o,o["current_and_next_five"],worlds,checker,root=alt["targets"][0])
            attempt["candidate"]=forced
            routes={k:v for k,v in forced["routes"].items() if len(v)==r["free"]["lower"][k]}
            routes[s]=alt["route"]
            missing=[k for k in worlds if k not in routes]
            if len(missing)<=8:
                for k in missing:
                    def check(obs,path):
                        return checker.call(visible=obs,scenario=k,targets=path)
                    constrained=solve(o,check,scenario=k,root=alt["targets"][0])
                    attempt.setdefault("constrained",{})[k]=constrained
                    if constrained["status"]=="MATCH" and len(constrained["route"])==r["free"]["lower"][k]:
                        routes[k]=constrained["route"]
            new=select(routes)
            if len(new)>len(tree):
                tree=new
            if len(tree)==len(worlds):
                break
    played=r["played"]
    if len(tree)==len(worlds):
        assert all(len(tree[s])==r["free"]["lower"][s] for s in worlds)
        i=r["prefix"]
        assert checker.call(game=two.replay_game(g),prefix=i,tree=tree)["finished"]
        actual="".join(g["turns"][i+k]["before"]["current_and_next_five"][-1] for k in (1,2))
        played=i+len(tree[actual])
        assert played<=r["baseline"]
    if attempts:
        print(r["seed"],r["lo"],len(tree),r["n"],r["baseline"],played,flush=True)
    return dict(seed=r["seed"],attempts=attempts,tree=tree,played=played)


def main(mode,group):
    two.init()
    if group=="development":
        games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz") if g["arm"]=="base"]
    else:
        games=ex.load(DATA/"base.jsonl.gz")
    rows=ex.load(DATA/(group+".jsonl.gz"))
    results=[retry(g,r,two.checker) for g,r in zip(games,rows,strict=True)]
    two.checker.close()
    path=DATA/("retry_"+group+".jsonl.gz")
    if mode=="write":
        with gzip.open(path,"wt") as f:
            for r in results:
                print(json.dumps(r,separators=(",",":")),file=f)
    else:
        assert ex.load(path)==json.loads(json.dumps(results))


if __name__=="__main__":
    main(*sys.argv[1:])

"""Joint relaxed search over every compatible two-piece suffix."""
import gzip
import json
import multiprocessing as mp
from pathlib import Path
import resource
import sys
from collections import Counter, defaultdict
from functools import lru_cache

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_window"))
from window import COLORS, Checker, tails, audit_game, replay_game, ex
from geometry import state, placements, FULL, Limit


def suffixes(o):
    assert o["hold"]
    bag=tails(o)
    return [a+b for a in bag for b in (bag.replace(a,"") or COLORS)]


def search(o,known,worlds,checker,limit=100000,root=None):
    """A shared prefix is enumerated once. Each suffix gets its own lower bound."""
    holes,cap=state(o)
    g=len(holes)
    n=len(worlds)
    all_bits=(1<<n)-1
    queues=[known+s for s in worlds]
    lower=[g]*n
    routes={}
    stats=Counter()
    stop="budget"
    for prep in range(len(known)+3-g):
        if g+max(len(cap),3)+4*prep>=20:
            stop="height"
            break

        @lru_cache(None)
        def visit(i,board,h,left,bits):
            if stats["nodes"]>=limit:
                raise Limit
            stats["nodes"]+=1
            if i==g:
                return [(bits,())]
            depth=i+prep-left
            by_piece=defaultdict(int)
            if depth<len(known):
                by_piece[known[depth]]=bits
            else:
                for j,q in enumerate(queues):
                    if bits>>j&1:
                        by_piece[q[depth]]|=1<<j
            found=[]
            for cur,group in by_piece.items():
                missing=group
                for dig in ([True,False] if left else [True]):
                    nxt=i+int(dig)
                    for swap,p,held in [(False,cur,h),(True,h,cur)]:
                        if swap and h==cur:
                            continue
                        for after in placements(board,p,holes[i],dig):
                            if depth==0 and root is not None:
                                masks=tuple(FULL^(1<<x) for x in reversed(holes[nxt:]))+after
                                if (swap,masks)!=(root["swap"],tuple(root["masks"])):
                                    continue
                            if not missing:
                                break
                            # Cache on the whole compatible group, even when
                            # only a subset still needs a witness here.
                            for mask,path in visit(nxt,after,held,left-int(not dig),group):
                                hit=mask&missing
                                if hit:
                                    masks=tuple(FULL^(1<<x) for x in reversed(holes[nxt:]))+after
                                    step=dict(piece=p,swap=swap,g=g-nxt,masks=masks)
                                    found.append((hit,(step,)+path))
                                    missing^=hit
            return found

        try:
            candidates=visit(0,cap,o["hold"],prep,all_bits)
        except Limit:
            stop="limit"
            break
        finally:
            stats["hits"]+=visit.cache_info().hits
            visit.cache_clear()
        possible=0
        for bits,path in candidates:
            assert not bits&possible
            possible|=bits
            for j,s in enumerate(worlds):
                if not bits>>j&1 or lower[j]!=g+prep:
                    continue
                assert len(path)==lower[j]
                q=queues[j]
                visible=dict(board_bottom_up=o["board_bottom_up"],deadline=o["deadline"],
                             hold=o["hold"],current_and_next_five=q[:6])
                proof=checker.call(visible=visible,scenario=q[6:],targets=path)
                if "route" in proof:
                    routes[s]=proof["route"]
                else:
                    stats["blocked"]+=1
        for j in range(n):
            if not possible>>j&1:
                assert lower[j]==g+prep
                lower[j]+=1
        if possible==all_bits:
            break
    return dict(lower=dict(zip(worlds,lower)),routes=routes,stats=dict(stats),stop=stop)


def select(routes,forced=False):
    # Maximize coverage among the stored witnesses subject to observation order.
    groups=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for s,r in routes.items():
        root=() if forced else tuple(r[0])
        second=tuple(r[0 if forced else 1])
        groups[root][s[0]][second].append(s)
    best={}
    for root,sub in groups.items():
        chosen={s:routes[s] for options in sub.values()
                for s in max(options.values(),key=len)}
        if len(chosen)>len(best):
            best=chosen
    return best


def evaluate(game):
    audit_game(game)
    base=replay_game(game)
    assert checker.call(game=base)["finished"]
    ts=base["turns"]
    i=next(i for i,t in enumerate(ts) if t["before"]["garbage"]==6)
    o=ts[i]["before"]
    worlds=suffixes(o)
    q=o["current_and_next_five"]
    free=search(o,q,worlds,checker)
    tree=select(free["routes"])
    n=len(worlds)
    played=len(ts)
    if len(tree)==n:
        assert checker.call(game=base,prefix=i,tree=tree)["finished"]
        # Score only after the simulator has executed the entire legal policy.
        suffix="".join(ts[i+k]["before"]["current_and_next_five"][-1] for k in (1,2))
        played=i+len(tree[suffix])
        assert played<=len(ts)
    result=dict(seed=game["seed"],task=game["task"],prefix=i,baseline=len(ts),played=played,
                n=n,free=free,lo=len(tree),hi=sum(x<=8 for x in free["lower"].values()))
    if tree:
        after=ts[i+1]["before"]
        assert after["hold"] and not ts[i]["added"]
        fixed={k:after[k] for k in ("hold","board_bottom_up","deadline","garbage")}
        forced=search(fixed,q[1:],worlds,checker)
        flo=len(select(forced["routes"],True))
        fhi=sum(x<=7 for x in forced["lower"].values())
        assert flo<=fhi<=result["hi"]
        result.update(forced=forced,flo=flo,fhi=fhi)
    return result


def init():
    global checker
    resource.setrlimit(resource.RLIMIT_CPU,(450,455))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    checker=Checker()


def run(mode,group="development"):
    assert mode in ("pilot","audit","write")
    if group=="development":
        games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz") if g["arm"]=="base"]
        assert len(games)==120
    else:
        assert group=="validation"
        from certify import run as generate
        import tempfile
        jobs=[(t,s+i,"base",0,0) for i in range(16)
              for t,s in (("fresh9",13718432001),("cap9",13762741001))]
        with tempfile.TemporaryDirectory() as tmp:
            games=generate("base",jobs,"audit" if mode=="audit" else tmp,data_dir=DATA)
    if mode=="pilot":
        games=games[:4]
    rows=[]
    with mp.Pool(4,init) as pool:
        for r in pool.imap(evaluate,games):
            rows.append(r)
            if len(rows)%10==0 or mode=="pilot":
                print(len(rows),r["lo"],r["hi"],r["n"],r["free"]["stats"],flush=True)
        pool.close()
        pool.join()
    path=DATA/(group+".jsonl.gz")
    if mode=="write":
        with gzip.open(path,"wt") as f:
            for r in rows:
                print(json.dumps(r,separators=(",",":")),file=f)
    if mode=="audit":
        assert ex.load(path)==rows
    print("delta",sum(r["played"]-r["baseline"] for r in rows),
          "losses",sum(r["lo"]>r.get("fhi",r["n"]) for r in rows))


if __name__=="__main__":
    run(*sys.argv[1:])

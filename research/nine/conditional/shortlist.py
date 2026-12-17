"""Offline only. Can any shortlisted second move keep the fixed-stream 13 on #161?"""
import gzip
import json
import subprocess
from experiment import here, plan, game, history, ranking

def call(binary, mode, obj):
    return subprocess.check_output(["prlimit","--cpu=90:90","--",binary,mode],
                                   input=json.dumps(obj).encode())


def solve():
    seed,base,n,_,common = plan(161,-1)
    s = base[n-1]
    assert n==2 and s["hold"] is None and s["draws"]==7 and set(s["deadline"])=={" "}
    stream = list(history(base))[-1]
    moves = json.loads(call(game,"--opening-locks",s))
    paths = {}
    for move in moves:
        rows = s["rows"].copy()
        for y,x in move["cells"]:
            assert 0<=y<20 and 0<=x<10 and not rows[y]&(1<<x)
            rows[y] |= 1<<x
        g = s["g"]-rows[:s["g"]].count(1023)
        rows = [r for r in rows if r!=1023]+[0]*rows.count(1023)
        paths[(move["hold"],tuple(rows))]=(move["path"],g)
    roots = json.loads(gzip.decompress((here.parent/"loss/roots.json.gz").read_bytes()))["161"][1]
    ordered = sorted((r for r in roots if r["final"] is not None),key=lambda r:(r["final"],r["id"]))
    assert len(ordered)==10
    ordered.append(roots[ranking[161]["witness"]["id"]])
    out = []
    for rank,r in enumerate(ordered,1):
        swap = r["swap"]
        path,g = paths[swap,tuple(r["rows"])]
        q = dict(rows=r["rows"],g=g,cap=13-n,hold=s["cur"] if swap else None,
                 stream=list(stream[s["draws"]-6+1+int(swap):]),limit=12000000,
                 disable_roof=False)
        answer = json.loads(call(game.parent/"known_window","--offline-physical",q))
        if answer["route"]:
            assert len(answer["route"])==11
            call(game,"--replay-finite-route",dict(seed=seed,shorter=13,
                 prefix=common+[path],suffix=answer["route"]))
        print(rank,r["id"],answer["tests"],flush=True)
        out.append(dict(rank=rank if rank<=10 else None,id=r["id"],path=path,query=q,**answer))
    assert out[-1]["route"]
    (here/"shortlist.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    solve()

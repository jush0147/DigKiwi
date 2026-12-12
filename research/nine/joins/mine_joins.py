"""Positive two-lock witnesses only. A miss never establishes uniqueness."""
from collections import Counter
import gzip
import json
from pathlib import Path
import subprocess
import sys
import resource

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import train
from audit import history, pieces


def turns_for(game):
    return [dict(s["obs"], path=s["keys"], turn=t, spawned=9, remaining=s["obs"]["g"])
            for t,s in enumerate(game["steps"])]


def verify(game,t,a,base,stream,seed=None):
    turns = base.copy()
    s = base[t]
    turns[t] = dict(s,path=a["keys"][0])
    draws = s["draws"]+1+int(s["hold"] is None and a["swap"])
    tail = stream[draws//7*7:draws]
    turns[t+1] = dict(base[t+1],rows=a["rows"],g=a["g"],remaining=a["g"],
        cur=stream[draws-6],q=list(stream[draws-5:draws]),draws=draws,
        mask=sum(1<<pieces.index(p) for p in pieces if p not in tail),
        hold=s["cur"] if a["swap"] else s["hold"], path=a["keys"][1])
    assert (a["swap"],a["rows"])!=(game["steps"][t]["swap"],base[t+1]["rows"])
    q,steps = train.replay(seed if seed is not None else train.source(game["index"]),turns)
    assert q==stream and steps[t+2]["obs"]==game["steps"][t+2]["obs"]
    assert steps[t]["swap"]==a["swap"] and steps[t]["after_rows"]==a["rows"]
    assert [x["keys"] for x in steps[t+2:]]==[x["keys"] for x in game["steps"][t+2:]]


def mine():
    games=train.routes()
    payload,refs=[],[]
    index=0
    for k,game in enumerate(games):
        for t,s in enumerate(game["steps"][:-1]):
            if t+2<game["pieces"]:
                goal=game["steps"][t+2]["obs"]
                assert set(s["obs"]["deadline"])==set(goal["deadline"])=={" "}
                payload.append(json.dumps(dict(s,goal=goal)).encode())
                refs.append((k,t,index))
            index+=1
    assert index==7636
    print(len(payload),"windows",flush=True)
    raw=subprocess.check_output([train.binary,"--nine-joins"],input=b"\n".join(payload))
    rows=[]
    for (k,t,j),line in zip(refs,raw.splitlines(),strict=True):
        chosen,count,alts=json.loads(line)
        if not alts:
            continue
        game=games[k]
        base=turns_for(game)
        stream=list(history(base))[-1]
        for a in alts:
            verify(game,t,a,base,stream)
        rows.append(dict(game=k,problem=game["index"],turn=t+1,index=j,
                         chosen=chosen,count=count,alts=alts))
    print(len(rows),Counter(len(r["alts"]) for r in rows),len({r["problem"] for r in rows}))
    raw=b"".join(json.dumps(r).encode()+b"\n" for r in rows)
    (here/"witnesses.jsonl.gz").write_bytes(gzip.compress(raw,mtime=0))
    print(resource.getrusage(resource.RUSAGE_CHILDREN))


if __name__=="__main__":
    mine()

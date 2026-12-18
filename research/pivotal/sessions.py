"""One-exchange paired sessions under three different endpoints. No outcome filtering."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from draw import HERE, SIZES, name
from exchange import consider
sys.path.append(str(HERE.parent/"tail_value"))
from pack import split
from clock_model import Clock
from report import save_csv
from tail_stats import paired_hit

MODEL = json.loads((HERE/"exchange.json").read_text())
TASKS=("finish161", "progress90", "finish175")


def read(z,r):
    i=int(r["i"])
    f=name(i,r["arm"])
    turns,end,_=split(z.read(f),r["seed"],r["arm"])
    paths=json.loads(gzip.decompress(z.read("path-"+f)))
    data=[]
    for j,(turn,p) in enumerate(zip(turns,paths,strict=True)):
        o=turn["observation"]
        keys=turn["decision"]["inputs"]
        err=isinstance(p,dict)
        if err:
            p=[0,False,0,False,None,0]
        # Reveal only whether the unchanged public test fired at THIS step.
        m=(turn["wall_us"],j==int(r["gate"]),j==int(r["bound"]),100-o["remaining"],
           len(keys),len(p[4] or keys),p[0],p[2],p[5],err)
        data.append((o,m))
    return (data,r)


def play(pair,task,exchange,clock=Clock(),model=MODEL,first_only=False):
    assert task in TASKS and len(pair)==(1 if first_only else 2) and clock.cap==2
    left=clock.seconds*1000
    limit=175 if task=="finish175" else 161
    trials=[]
    for position,(data,r) in enumerate(pair):
        if left<clock.setup+100*clock.slot(1):
            break
        before=left
        left-=clock.setup
        check_at=-1
        played=0
        hit=False
        for j,(o,m) in enumerate(data[:limit]):
            if task=="finish161" and (m[1] or m[2]):
                reason="bound" if m[2] else "gate"
                left=max(0,left-15)
                break
            if position==0 and exchange and check_at<0:
                stop=consider(o,left,clock.setup,limit,model)
                if stop is not None:
                    check_at=j
                    if stop:
                        reason="exchange"
                        left=max(0,left-15)
                        break
            # Same conservative compute allowance, even on proxy trials
            # where no 161-specific impossibility proof is applied.
            left-=clock.price(m,True)
            if left<0:
                left=0
                reason="time"
                break
            if clock.unsafe(m):
                reason="abort"
                break
            played+=1
        else:
            # No terminal, progress or outcome field is consulted until play ends.
            reason=r["status175"] if limit==175 else r["status"]
            hit=reason=="finish" or (reason=="limit" and task=="progress90" and int(r["digs"])>=90)
        trials.append(dict(index=int(r["i"]),before=before,check_at=check_at,played=played,
                           reason=reason,hit=int(hit),after=left))
        if hit or reason in {"abort","time","finish","no_move"}:
            break
    return trials


def measure(pairs):
    base=[any(x["hit"] for x in a) for a,b in pairs]
    changed=[any(x["hit"] for x in b) for a,b in pairs]
    sacrificed=[(a,b) for a,b in pairs if b[0]["reason"]=="exchange"]
    return dict(n=len(pairs),hits=paired_hit(changed,base),
                exchanges=len(sacrificed),checked=sum(b[0]["check_at"]>=0 for a,b in pairs),
                abandoned_first_hits=sum(a[0]["hit"] for a,b in sacrificed),
                second_hits_after_exchange=sum(len(b)>1 and b[1]["hit"] for a,b in sacrificed),
                starts=[sum(len(p[i]) for p in pairs) for i in (0,1)],
                reasons=[Counter(x["reason"] for p in pairs for x in p[i]) for i in (0,1)])


def run(folder):
    with (folder/"paired.csv").open() as f:
        rows=list(csv.DictReader(f))
    with (folder/"sessions.csv").open() as f:
        truth={(r["arm"],int(r["session"]),int(r["index"])):r for r in csv.DictReader(f)
               if r["rule"]=="gate"}
    out,details={},[]
    with ZipFile(folder/"games.zip") as z:
        for arm,n in SIZES.items():
            games=[read(z,r) for r in rows if r["arm"]==arm]
            assert len(games)==n
            out[arm]={}
            for task in TASKS:
                pairs=[]
                for i in range(0,n,2):
                    a,b=pair=[play(games[i:i+2], task, rule) for rule in (False,True)]
                    if task=="finish161":
                        for x in a:
                            expected=truth.pop((arm,i//2,x["index"]))
                            assert (expected["reason"],int(expected["played"]))==(x["reason"],x["played"])
                            assert abs(float(expected["left_before"])-x["before"])<1e-6
                    if b[0]["reason"]!="exchange":
                        assert [(x["reason"],x["played"]) for x in a]==[(x["reason"],x["played"]) for x in b]
                    pairs.append(pair)
                    for rule,trial in enumerate(pair):
                        details.extend(dict(arm=arm,task=task,exchange=rule,pair=i//2,**x) for x in trial)
                out[arm][task]=measure(pairs)
    assert not truth
    save_csv(folder/"exchange_sessions.csv",details)
    (folder/"exchange_sessions.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    assert __debug__
    run(Path(sys.argv[1]))

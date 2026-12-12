"""Three fresh, independent policy runs per board, paired by the simulator seed."""
import gzip
import hashlib
import json
import os
import resource
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent/"conditional"))
from experiment import game, history, model

arms = ("original","once","repeat")
orders = list(permutations(arms))


def seed(i):
    return str(int.from_bytes(hashlib.sha256(f"nine-once-v1/{i}".encode()).digest()[:8],"big"))


def play(i, source, arm):
    path = here/"games"/f"{i:02}-{arm}.gz"
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if not path.exists():
        env = {k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
        env["NINE_LOG_TURNS"]="1"
        if arm!="original":
            env["NINE_DIRECT_TOP3"]="1"
        if arm=="once":
            env["NINE_DIRECT_ONCE"]="1"
        start = resource.getrusage(resource.RUSAGE_CHILDREN)
        p = subprocess.run(["prlimit","--cpu=90:90","--",game,source,"9","0","formal","nine",model],
                           env=env,check=True,capture_output=True)
        stop = resource.getrusage(resource.RUSAGE_CHILDREN)
        head,body = p.stdout.split(b"\n",1)
        h = dict(json.loads(head),arm=arm,sha256=digest,log=p.stderr.decode().splitlines(),
                 cpu_s=stop.ru_utime+stop.ru_stime-start.ru_utime-start.ru_stime)
        path.write_bytes(gzip.compress(json.dumps(h).encode()+b"\n"+body,mtime=0))
    raw=gzip.decompress(path.read_bytes())
    h,*steps,end=map(json.loads,raw.splitlines())
    assert h["args"][:5]==[source,"9","0","formal","nine"]
    assert h["sha256"]==digest and h["arm"]==arm
    assert end["status"] in ("finish","cap") and end["pieces"]==len(steps)
    subprocess.run([game,"--replay" if end["status"]=="finish" else "--replay-cap"],input=raw,check=True)
    changes=[]
    for first,second in zip(h["log"][::2],h["log"][1::2],strict=True):
        tag,rank,idx,alt,base=first.split()
        marker,t=second.split()
        assert tag=="NINE_DIRECT" and marker=="NINE_DIRECT_TURN"
        assert int(rank) in (2,3) and int(alt)<int(base)
        changes.append(dict(turn=int(t),rank=int(rank),candidate=int(idx),gap=int(base)-int(alt)))
    turns=[x["turn"] for x in changes]
    assert turns==sorted(set(turns)) and set(turns)<=set(range(1,5))
    assert len(turns)<={"original":0,"once":1,"repeat":4}[arm]
    return dict(**end,score=end["pieces"] if end["status"]=="finish" else 49,
                cpu_s=h["cpu_s"],nodes=sum(x["nodes"] for x in steps),changes=changes),steps


def trial(i):
    rows,turns={},{}
    for arm in orders[i%6]:
        rows[arm],turns[arm]=play(i,seed(i),arm)
    seq=[list(history(t))[-1] for t in turns.values()]
    assert all(max(seq,key=len).startswith(s) for s in seq)
    changes=rows["repeat"]["changes"]
    assert rows["once"]["changes"]==changes[:1]
    for a,b,k in [("original","once",0),("once","repeat",1)]:
        if len(changes)<=k:
            assert turns[a]==turns[b]
        else:
            t=changes[k]["turn"]-1
            assert turns[a][:t]==turns[b][:t]
            left,right=turns[a][t],turns[b][t]
            assert left["path"]!=right["path"]
            assert all(left[key]==right[key] for key in left if key!="path")
    print(i,*(rows[a]["score"] for a in arms),len(changes),flush=True)
    return dict(i=i,seed=seed(i),**rows)


if __name__=="__main__":
    (here/"games").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(trial,range(24)))
    (here/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

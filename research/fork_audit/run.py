"""Separate fixed-stream retrospective tests from six-lock public tests."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import sys

out = Path(__file__).resolve().parent
bank = out.parent/"route_bank"
sys.path.insert(0,str(bank))
from export import history
from mine import run, solver, game, source, public

forks = {r["index"]:r["turn"]-1 for r in json.loads((out.parent/"route_fit/forks.json").read_text())}


def record(i):
    data = json.load(gzip.open(bank/"raw"/f"{i:04}.gz"))
    assert data["seed"]==source(i)
    return data


def verify(i, turns, t, route):
    req = dict(seed=source(i),prefix=[x["path"] for x in turns[:t]],suffix=route,shorter=t+len(route))
    run([game,"--replay-finite-route"],req)


def offline(i, recheck=False):
    data = record(i)
    base,demo = data["original"],data["improved"]
    t = forks[i]+1
    after = base[t]
    seq = list(history(base))[-1]
    stream = seq[after["draws"]-6:]
    assert stream[:6]==after["cur"]+"".join(after["q"]) and set(after["deadline"])=={" "}
    cap = len(demo)-t
    query = dict(try_witness=not recheck,disable_roof=recheck,rows=after["rows"],g=after["g"],hold=after["hold"],stream=list(stream),cap=cap)
    answer = json.loads(run([solver,"--offline-physical"],query))
    if answer["route"]:
        assert len(answer["route"])<=cap
        verify(i,base,t,answer["route"])
    return dict(index=i,fixed=t,target=len(demo),**answer)


def save(i):
    path = out/"fixed"/f"{i:04}.json"
    if not path.exists():
        data = offline(i)
        path.write_text(json.dumps(data)+"\n")
        print(i,data["tests"],flush=True)


if __name__=="__main__":
    (out/"fixed").mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save,sorted(forks)[int(sys.argv[2]):int(sys.argv[3])]))

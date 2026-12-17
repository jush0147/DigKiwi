"""Locate the first irreversible loss on a fixed realized 7-bag stream."""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

here = Path(__file__).resolve().parent
data = here.parent / "self"
sys.path.insert(0, str(here.parents[1] / "route_bank"))
from export import replay
from mine import solver, game, run


def read(i, arm):
    with gzip.open(data / "train" / f"{i:03}-{arm}.gz") as f:
        header, *turns, end = map(json.loads, f)
    assert end["status"] == "finish" and len(turns) == end["pieces"]
    seed = header["args"][0]
    stream, steps = replay(seed, turns)
    return seed, stream, steps


def trace(row):
    i, target = row["index"], row["pieces"]
    seed, stream, base = read(i, "nine")
    k, other, short = read(i, row["arm"])
    assert seed == k and stream.startswith(other) and len(short) == target < len(base)
    def move(a):
        return a["swap"], a["after_rows"], a["after_g"]
    start = next(t for t, (a,b) in enumerate(zip(base,short)) if move(a) != move(b))
    assert base[start]["obs"] == short[start]["obs"]
    def verify(t, route):
        assert t + len(route) == target
        run([game, "--replay-finite-route"], dict(seed=seed, shorter=target,
            prefix=[s["keys"] for s in base[:t]], suffix=route))
    verify(start, [s["keys"] for s in short[start:]])
    lo, hi = start, target
    logs = []
    for t in range(start+1, target):
        s = base[t]["obs"]
        assert set(s["deadline"]) == {" "}
        q = stream[s["draws"]-6:]
        assert q[:6] == s["cur"]+"".join(s["q"])
        query = dict(rows=s["rows"], hold=s["hold"], stream=list(q), g=s["g"],
                     cap=target-t, disable_roof=True)
        if not pilot:
            query["limit"] = 12000000
        result = json.loads(run(["prlimit","--cpu=120:120","--",solver,"--offline-physical"],query))
        logs.append(dict(prefix=t, query=query, **result))
        status = result["tests"][0][1]
        if status == "FOUND":
            verify(t, result["route"])
            lo = t
        elif status == "PROVED-UNSAT":
            hi = t
            break
        else:
            assert status == "UNKNOWN"
    print(i, start+1, lo+1, hi, flush=True)
    return dict(index=i, seed=seed, arm=row["arm"], original=len(base), target=target,
                divergence=start+1, first_loss=[lo+1,hi], checks=logs)


if __name__ == "__main__":
    pilot = sys.argv[2:] == ["pilot"]
    jobs = [r for r in json.loads((data/"bounds.json").read_text()) if r["lower"] == r["pieces"]]
    assert len(jobs) == 14
    with ThreadPoolExecutor(3 if pilot else 2) as pool:
        results = list(pool.map(trace, jobs))
    (here/("pilot.json" if pilot else "trace.json")).write_text(json.dumps(results,indent=2)+"\n")

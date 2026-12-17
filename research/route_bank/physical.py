"""Optional offline certificate refinement. No offline paths enter the training file."""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from export import history
from mine import game, out, run, solver


def refine(path):
    record = json.loads(gzip.decompress(path.read_bytes()))
    tests = record["proof"]["tests"]
    if not tests or tests[-1][1] != "RELAXED-POSSIBLE":
        return None
    opening = record["original"][0]
    cap = record["proof"]["lower"]
    query = dict(rows=opening["rows"], hold=None, g=9, cap=cap,
                 stream=list(list(history(record["original"]))[-1]))
    answer = json.loads(run([solver, "--offline-physical"], query))
    if answer["route"]:
        assert len(answer["route"]) == cap
        run([game, "--replay-finite-route"], dict(seed=record["seed"], prefix=[],
                                                 suffix=answer["route"], shorter=cap))
    return dict(index=record["index"], cap=cap, **answer)


if __name__ == "__main__":
    target = out/"offline.json"
    results = json.loads(target.read_text()) if target.exists() and "--resume" in sys.argv else []
    seen = {row["index"] for row in results}
    pending = [p for p in sorted((out/"raw").glob("*.gz")) if int(p.stem) not in seen]
    with ThreadPoolExecutor(4) as pool:
        results.extend(r for r in pool.map(refine, pending) if r)
    results.sort(key=lambda row:row["index"])
    (out/"offline.json").write_text(json.dumps(results, indent=2)+"\n")

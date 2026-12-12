"""Post-evaluation only. Fixed-stream lower bounds, never used by either player."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import sys
from validate import out

sys.path.insert(0, str(out.parent / "route_bank"))
from mine import certify


def lower(i):
    completed = {}
    for arm in ("base", "trained"):
        with gzip.open(out / "test" / f"{i:03}-{arm}.gz") as f:
            header, *turns, end = map(json.loads, f)
        if end["status"] == "finish":
            completed[arm] = turns
    if not completed:
        return dict(index=i, certified=[])
    best = min(completed.values(), key=len)
    proof = certify(best, len(best))
    assert proof["lower"] <= len(best)
    return dict(index=i, certified=[a for a, t in completed.items()
                                    if len(t) == proof["lower"]], **proof)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        records = list(pool.map(lower, range(64)))
    (out / "bounds.json").write_text(json.dumps(records, indent=2) + "\n")
    for arm in ("base", "trained"):
        print(arm, sum(arm in r["certified"] for r in records))

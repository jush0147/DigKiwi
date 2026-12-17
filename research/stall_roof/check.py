"""Check the fork and count ordinary clears on independently replayed plans."""
import gzip
import json
from pathlib import Path

root = Path(__file__).parent
with gzip.open(root.parent / "ceiling_proof/validation-2-certify-high.jsonl.gz") as f:
    original = json.loads(f.readlines()[6])

for width in (96, 2048):
    with gzip.open(root / f"fork-{width}.jsonl.gz") as f:
        r = json.loads(f.readlines()[-1])
    for field in ("rows", "cur", "hold", "q", "g", "deadline"):
        assert r[field] == original[field]
    p = r["plans"][-1]
    assert p["queries"][-1][:3] == [1, 7, "PROVED-UNSAT"]
    assert len(p["keys"]) == p["locks"] == 7 and p["digs"] == 0
    cells = lambda rows: sum(row.bit_count() for row in rows)
    removed = cells(r["rows"]) + 4 * p["locks"] - cells(p["endpoint_rows"])
    assert removed % 10 == 0
    assert removed == 20
    assert [row for lock in r["cleared_initial_rows_by_lock"] for row in lock] == [9, 8]
    print(width, "ordinary rows", removed // 10, "CPU seconds", p["cpu_us"] / 1e6)

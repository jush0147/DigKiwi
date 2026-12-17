"""Check the 48-lock diagnosis directly against the archived move traces."""
import gzip
import json
from pathlib import Path

here = Path(__file__).resolve().parent


def trace(path):
    with gzip.open(path, "rt") as f:
        header, *turns, end = map(json.loads, f)
    prefix = int(header["args"][2])
    return turns[prefix:], end


old, end = trace(here.parent / "ceiling_proof/validation-2-certify-high.jsonl.gz")
assert (len(old), end["status"], end["cleared"]) == (48, "cap", 2)
after = [row["g"] for row in old[1:]] + [9 - end["cleared"]]
dig_locks = [i for i, (row, g) in enumerate(zip(old, after), 1) if row["g"] > g]
assert dig_locks == [1, 3]
for row in old[3:]:
    plan = row["plans"][-1]
    assert (plan["digs"], plan["locks"]) == (0, 1)
    assert [1, 7, "UNKNOWN", 240001, "geometry_limit"] in plan["queries"]

# Moves 4..47 have recorded before/after boards. In a no-refill interval
# each lock adds four cells and each full row removes ten.
def occupied(row):
    return sum(bits.bit_count() for bits in row["rows"])


assert all((r["rows"][6] ^ 1023) == 1 << 8 and r["rows"][8] & (1 << 8) for r in old[3:])
assert 4 * 44 + occupied(old[3]) - occupied(old[47]) == 10 * 15

for mode in ["certify", "certify-high"]:
    now, end = trace(here / f"{mode}-2.jsonl.gz")
    same_moves = sum(a["path"] == b["path"] for a, b in zip(now, old))
    print(mode, end, "identical move inputs", same_moves, "of", len(old))
    print("retained decisions", sum(row["plans"][-1]["kept"] for row in now))

"""Reconstruct both first moves from the recorded public state and input keys."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve() / "known_window"
size = int(sys.argv[2])
count = 0
for row in map(json.loads, gzip.open(out / f"pairs-{size}.jsonl.gz")):
    y = row["label"]
    args = dict(y["public"], draws=[], budget=y["budget"])
    def verify(**extra):
        return json.loads(subprocess.check_output(
            [binary, "--finish-branch"], input=json.dumps(dict(args, **extra)).encode()
        ))
    result = verify(action=y["keys"][0], replay=y["keys"][1:])
    assert result["remaining"][-1] == 0 and len(result["remaining"]) == y["budget"]
    result = verify(action=y["alternative"], verify_exclusion=True)
    assert result["excluded"]
    count += 1
assert count == size
print(f"{count} witness paths replayed and alternative exclusions reproduced")

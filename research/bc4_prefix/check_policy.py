"""Compare digkiwi-hunt outputs from the vanilla and optimized builds."""
import hashlib
import json
from pathlib import Path
import sys


def read(path):
    head, *turns, end = map(json.loads, path.read_bytes().splitlines())
    assert head == dict(seed="1234567", source="uniform", limit=None, audit=False, cache="on",
                        panel="margin", policy="bc4-h10-b36-m-v1")
    cpu = end.pop("cpu_us")
    assert end == dict(status="finish", cleared=100, pieces=181)
    assert len(turns) == 181
    for i, t in enumerate(turns):
        assert t["turn"] == i and len(t["q"]) == 5
        for stage in t["profile"]["stages"]:
            assert stage[0] != "flux"
            stage[1] = 0
    return [head, *turns, end], cpu


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    a, c1 = read(Path(sys.argv[1]))
    b, c2 = read(Path(sys.argv[2]))
    assert a == b
    blob = json.dumps(a, sort_keys=True, separators=(",", ":")).encode()
    print(json.dumps(dict(seed="1234567", turns=len(a)-2, vanilla_cpu_us=c1,
                          prefix_cpu_us=c2, canonical_sha256=hashlib.sha256(blob).hexdigest())))

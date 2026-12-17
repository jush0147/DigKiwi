"""Verify matching formal BC-4 actions until the first divergent lock."""
import gzip
import json
from pathlib import Path

out = Path(__file__).resolve().parent
for case in ("reg2", "a", "b", "c", "d"):
    def load(arm):
        with gzip.open(out / f"{case}-{arm}.jsonl.gz") as f:
            header, *turns, end = map(json.loads, f)
        return int(header["args"][2]), turns, end

    prefix, base, _ = load("base")
    _, hybrid, _ = load("hybrid")
    common = True
    for i, r in enumerate(hybrid[prefix:], prefix):
        comp = r["comparisons"]
        assert len(comp) == len(r["plans"]) in (1, 2)
        if common:
            assert all(base[i][k] == r[k] for k in ("rows", "hold", "cur", "q"))
            assert comp[0]["base"] == base[i]["path"]
        for c in comp:
            if c["take"]:
                assert c["tests"] and all(t["result"] == "EXCLUDED" for t in c["tests"])
            if c["same"]:
                assert not c["take"]
        chosen = lambda c: c["candidate"] if c["take"] else c["base"]
        moves = chosen(comp[-1])
        if len(comp) == 2:
            assert r["hold"] is None and comp[-1]["after_empty_hold"]
            assert chosen(comp[0]).startswith("[Hold")
            assert r["after_hold_queue"][:4] == r["q"][1:]
            moves = "[Hold" + (", " + moves[1:] if moves != "[]" else "]")
        assert moves == r["path"]
        common = common and r["path"] == base[i]["path"]
    print(case, "ok")

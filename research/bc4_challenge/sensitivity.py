"""First pre-hold geometry timeout per game, ignoring the game's final score."""
import gzip
import json
import subprocess
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()

def sample_game(case):
    with gzip.open(out / f"{case}-hybrid.jsonl.gz") as f:
        states = list(map(json.loads, f))[1:-1]
    unresolved = ((r, q) for r in states if r.get("plans") for q in r["plans"][0]["queries"]
                  if q[2] == "UNKNOWN" and q[4] == "geometry_limit")
    sample = next(unresolved, None)
    if sample:
        state, query = sample
        result = subprocess.check_output(
            [bins / "known_window", "--audit-query", str(query[0]), str(query[1])],
            input=json.dumps(state).encode(),
        )
        report = json.loads(result)
        assert report["runs"][0]["result"] == "UNKNOWN"
        return dict(case=case, **report)
    else:
        return dict(case=case, sample=None)

with ThreadPoolExecutor(2) as pool:
    rows = list(pool.map(sample_game, ("reg2", "a", "b", "c", "d")))
(out / "sensitivity.json").write_text(json.dumps(rows, indent=2) + "\n")

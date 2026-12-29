"""Fast exact test, independent of the search. Only for the fixed question in COVER.md."""

import json
import sys
from pathlib import Path


def missing(exits):
    keep = set(exits)
    if any(type(e) is not int or not 0 <= e < 482 for e in keep):
        raise ValueError("Expected 0-based IDs from 0 through 481.")
    data = Path(__file__).parent / "evidence"
    clauses = json.loads((data / "requirements.json").read_text())
    return [c for c in clauses if keep.isdisjoint(c)]


if __name__ == "__main__":
    keep = list(map(int, sys.argv[1:]))
    bad = missing(keep)
    if bad:
        cases = (Path(__file__).parent / "evidence" / "small0").read_text().splitlines()
        print("Missing clauses", len(bad))
        for clause, requests in map(json.loads, cases):
            if clause in bad:
                print("Must retain at least one of", clause)
                print("Lost joint T success on", requests)
                break
        sys.exit(1)
    print("Preserves every nonnegative short and long weight on this example.")

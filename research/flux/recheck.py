"""Rerun a saved transcript from a fresh process and compare all decisions."""
import gzip
import json
from pathlib import Path
import subprocess
import sys


def recheck(directory, runner, seed):
    filename = directory / f"{seed}.jsonl.gz"
    reference = gzip.decompress(filename.read_bytes())
    records = list(map(json.loads, reference.splitlines()))
    cmd = [runner, str(seed), "uniform", "161", "on", "margin"]
    actual = list(map(json.loads, subprocess.check_output(cmd).splitlines()))
    assert len(actual) == len(records)
    for old, new in zip(records, actual):
        for row in (old, new):
            row.pop("cpu_us", None)
            if "profile" in row:
                for stage in row["profile"]["stages"]:
                    stage[1] = 0
        assert old == new, old.get("turn")
    if actual[-1]["status"] == "finish":
        # This built-in audit replays the entire input and searches selected
        # checkpoints. The comparison above searched every turn.
        cmd[3] = "audit"
        audit = subprocess.check_output(cmd, input=reference)
        end = json.loads(audit.splitlines()[-1])
        end.pop("cpu_us")
        assert end == actual[-1]
    print(seed, actual[-1])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv) < 4:
        raise SystemExit("recheck.py TRACE_DIRECTORY RUNNER SEED [SEED ...]")
    root = Path(sys.argv[1])
    binary = Path(sys.argv[2])
    for arg in sys.argv[3:]:
        recheck(root, binary, arg)

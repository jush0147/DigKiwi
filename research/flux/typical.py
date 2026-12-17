"""Supplementary full-length games for the original unfiltered sample.

These measurements are separate from the official 161-piece test. Compare
all shared actions and states with the original 161-mode trace before
reporting an uncensored length. Run from the repository root.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

from run import BLIND, draw


def measure(runner, trace):
    header, *rows, end = map(json.loads, gzip.decompress(trace).splitlines())
    seed = header["seed"]
    assert end["status"] == "excluded" and header["limit"] == 161
    raw = subprocess.check_output(
        [runner, seed, "uniform", "full", "on", "margin"], stderr=subprocess.PIPE)
    h, *game, result = map(json.loads, raw.splitlines())
    assert h == {**header, "limit": None}
    assert len(game) == result["pieces"] and len(game) >= end["pieces"]
    for record, full in zip(rows, game):
        old = record.get("stop", record)
        for key, value in old.items():
            if key not in ("non_o_upper", "profile"):
                assert full[key] == value, (seed, old["turn"], key)
    paths = "".join(t["path"] + "\n" for t in game)
    return [seed, result["status"], result["cleared"], result["pieces"], result["cpu_us"],
            hashlib.sha256(paths.encode()).hexdigest()]


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    runner = Path(sys.argv[1])
    with zipfile.ZipFile(Path(__file__).with_name("evidence") / "study.zip") as archive:
        manifest = json.loads(archive.read("draw.json"))
        report = json.loads(archive.read("blind.json"))
        seeds = struct.unpack(f"<{BLIND}Q", draw(manifest["key"], -1, 0, BLIND))
        assert [int(g["seed"]) for g in report["games"]] == list(seeds)
        traces = [archive.read(f"{s}.jsonl.gz") for s in seeds]
        for trace, game in zip(traces, report["games"]):
            assert hashlib.sha256(trace).hexdigest() == game["sha256"]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["seed", "status", "cleared", "pieces", "cpu_us", "paths_sha256"])
    with ThreadPoolExecutor(max_workers=4) as pool:
        writer.writerows(pool.map(lambda trace: measure(runner, trace), traces))


if __name__ == "__main__":
    main()

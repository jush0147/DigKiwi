"""Replay the eight archived A games. Only the archived action advances the game."""
import concurrent.futures
import gzip
import json
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
repo = out.parents[1]
binary = Path(sys.argv[1]).resolve()

def run(index):
    source = (out.parent / "zero_local" / "raw" / f"{index}-A.jsonl.gz")
    replay = gzip.decompress(source.read_bytes())
    header, *turns, end = map(json.loads, replay.splitlines())
    rows = []
    for anchor in (0, 53, 73):
        command = ["prlimit", "--cpu=90:90", "--", binary, header["args"][0],
                   "A", "probe", f"numeric={anchor}"]
        result = subprocess.run(command, input=replay, stdout=subprocess.PIPE, cwd=repo, check=True)
        _, *records, finish = map(json.loads, result.stdout.splitlines())
        assert finish["status"] == end["status"] == "finish"
        assert finish["pieces"] == end["pieces"]
        assert [r["turn"] for r in records] == [24, 60, 96]
        for r in records:
            if anchor == 0:
                assert r["proposal"] == turns[r["turn"]]["path"]
            r.update(index=index, anchor=anchor)
            rows.append(r)
    return rows

if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(run, range(8)))
    data = "".join(json.dumps(r, separators=(",", ":")) + "\n" for group in results for r in group)
    (out / "raw.jsonl.gz").write_bytes(gzip.compress(data.encode(), mtime=0))

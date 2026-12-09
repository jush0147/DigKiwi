"""One Linux CPU shard. Keeps the full JSONL, including failed/partial games."""
import concurrent.futures
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

index, binary, dest = int(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
mode = sys.argv[4] if len(sys.argv)>4 else "original"
assert mode in ("original","react","probe-react","react-all")
dest.mkdir(parents=True, exist_ok=True)
seed = int.from_bytes(hashlib.sha256(f"DigKiwi/zero-local/20261209/{index}".encode()).digest()[:8], "big")


def game(arm, probe=False):
    suffix = "-probe" if probe else ""
    cmd = ["prlimit", "--cpu=3000:3000", "--", binary, str(seed), arm]
    if mode!="original" and arm!="A":
        cmd.append("react")
    source = None
    if probe:
        cmd.append("probe")
        source = gzip.decompress((dest / f"{index}-A.jsonl.gz").read_bytes())
    output = dest / f"{index}-{arm}{suffix}.jsonl"
    with output.open("wb") as f:
        proc = subprocess.run(cmd, input=source, stdout=f)
    data = output.read_bytes()
    output.with_suffix(".jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    output.unlink()
    proc.check_returncode()
    rows = list(map(json.loads, data.splitlines()))
    assert rows[-1]["status"] in ("finish", "topout", "no_move", "cap")
    for t in rows[1:-1]:
        p = t["profile"]
        assert p["exact"] == p["wide"] == (arm == "C" or t["terminal"])
        if arm != "A":
            assert t["plan"] == t["g"]
            assert all(stage[3][3:] == [0, 0] for stage in p["stages"])
        if arm == "B" and not t["terminal"]:
            assert p["skip"] is False
    print(index, arm, suffix, rows[-1], flush=True)


with concurrent.futures.ThreadPoolExecutor(3) as pool:
    if mode!="probe-react":
        list(pool.map(game, "BC" if mode=="react" else "ABC"))
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    if mode!="react":
        list(pool.map(lambda arm: game(arm, True), "BC"))

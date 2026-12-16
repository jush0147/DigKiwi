"""Re-search the best official finish with vanilla digkiwi-hunt, then audit."""
import gzip
import json
from pathlib import Path
import sys
import zipfile

from study import digest, execute
from review import decompressed, read, replay


def canonical(raw):
    head, *turns, end = map(json.loads, raw.splitlines())
    del end["cpu_us"]
    for t in turns:
        for stage in t["profile"]["stages"]:
            stage[1] = 0
    return json.dumps([head, *turns, end], sort_keys=True, separators=(",", ":")).encode()


def recheck(folder, vanilla, output, early=False):
    files = [f"final-{i:02}" for i in range(4)]
    if not early:
        files.extend(f"blind-{i:02}" for i in range(64))
    games = [(name, read(folder, name+".json")) for name in files]
    count = min(m["pieces"] for _,m in games if m["status"] == "finish")
    output.mkdir(parents=True, exist_ok=True)
    for name, game in games:
        if game["status"] != "finish" or game["pieces"] != count:
            continue
        raw = decompressed(folder, name+".gz", game["sha256"])
        seed = game["seed"]
        cap = json.loads(raw.splitlines()[0])["limit"]
        result = replay(raw, seed, cap)
        binary_hash = digest(vanilla.read_bytes())
        trace = output / (seed+".jsonl.gz")
        receipt = output / (seed+".json")
        if receipt.exists():
            report = json.loads(receipt.read_text())
            assert report["binary"] == binary_hash
            rerun = gzip.decompress(trace.read_bytes())
            assert report["sha256"] == digest(rerun)
        else:
            def run(mode, data=b""):
                return execute([vanilla, seed, "uniform", mode, "on", "margin"], data)
            rerun, cost = run(str(cap) if cap else "full")
            assert canonical(rerun) == canonical(raw)
            audit, audit_cost = run("audit", raw)
            last = json.loads(audit.splitlines()[-1])
            assert last["status"] == "finish" and last["pieces"] == count and last["cleared"] == 100
            report = dict(seed=seed, binary=binary_hash, sha256=digest(rerun), canonical=digest(canonical(raw)),
                          cpu_s=cost["cpu_s"], audit_cpu_s=audit_cost["cpu_s"], **result)
            trace.write_bytes(gzip.compress(rerun, mtime=0))
            (output / (seed+".audit.jsonl")).write_bytes(audit)
            receipt.write_text(json.dumps(report, indent=2)+"\n")
        assert canonical(rerun) == canonical(raw)
        assert report["canonical"] == digest(canonical(raw))
        print(name, report, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    data, vanilla, output = map(Path, sys.argv[1:4])
    if data.is_dir():
        recheck(data, vanilla, output, "--finals-only" in sys.argv)
    else:
        with zipfile.ZipFile(data) as z:
            recheck(zipfile.Path(z), vanilla, output)

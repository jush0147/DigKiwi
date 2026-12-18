"""Supplementary latency checks, independent of all frozen decisions and clocks."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter_ns
from zipfile import ZipFile

from archive import N, ARMS, check, name
from calibrate import quant, replay
from gate import impossible, low


def stats(ms):
    if not ms:
        return None
    return dict(n=len(ms), avg=mean(ms), p50=quant(ms, .50), p95=quant(ms, .95),
                p99=quant(ms, .99), maximum=max(ms), over15=sum(v > 15 for v in ms))


def overhead(folder, binary):
    runs = {}
    for fixture in ("flux-2pps", "field-100l"):
        for arm in ("dart", "shield"):
            times = replay(binary, arm, fixture)
            runs[fixture + "/" + arm] = dict(stats=stats(times), times=times)
    with ZipFile(folder / "games.zip") as z:
        seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
        groups = defaultdict(list)
        for i in range(N):
            for arm in ARMS:
                path = name(i, arm)
                for p in json.loads(gzip.decompress(z.read("path-" + path))):
                    groups["glide"].append(p[5]/1000)
                    if p[4]:
                        groups["glide_change"].append(p[5]/1000)
                if arm != "kite":
                    continue
                turns, _ = check(z.read(path), seeds[i], arm)
                for t in turns:
                    o = t["observation"]
                    start = perf_counter_ns()
                    if not low(o) or o["remaining"] > t["upper_161"]:
                        break
                    stop = impossible(o, t["upper_161"])
                    ms = (perf_counter_ns()-start)/1e6
                    groups["gate_kite"].append(ms)
                    if t["upper_161"] <= o["remaining"] + 4:
                        groups["gate_kite_near"].append(ms)
                    if stop:
                        break
    data = dict(offline_rpc_ms=runs, passes_ms={k: stats(v) for k, v in groups.items()})
    (folder / "overhead.json").write_text(json.dumps(data, indent=2)+"\n")
    print(data["passes_ms"])


if __name__ == "__main__":
    overhead(Path(sys.argv[1]), sys.argv[2])

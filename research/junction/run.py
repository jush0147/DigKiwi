"""Build the lower certificate, coverage proof and executable tables."""
import gzip
import json
from pathlib import Path
import sys
from cover import certify
from blocks import STAGES
from law import measure

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    folder = Path(sys.argv[1])
    covers, moves, stats = certify(folder)
    geo = json.loads((folder/"geo.json").read_bytes())
    reach = json.loads((folder/"reach.json").read_bytes())
    results, policy = measure(covers, geo, reach)
    results["opening"] = stats
    results["reach"] = dict(queries=len(reach), legal=sum(bool(v) for v in reach.values()))
    packet = dict(openings=moves, stages=STAGES, policy=policy, reach=reach)
    with (folder/"policy.json.gz").open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as f:
            f.write(json.dumps(packet, sort_keys=True, separators=(",", ":")).encode())
    (folder/"summary.json").write_text(json.dumps(results, indent=2)+"\n")

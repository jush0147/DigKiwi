"""Exploratory cost accounting and conversion diagnostics, never a new policy."""
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from draw import name, SIZES


def run(folder):
    with (folder / "paired.csv").open() as f:
        all_rows = list(csv.DictReader(f))
    out = {}
    with ZipFile(folder / "games.zip") as z:
        for arm, n in SIZES.items():
            rows = [r for r in all_rows if r["arm"] == arm]
            assert len(rows) == n
            active = []
            for r in rows:
                k = name(int(r["i"]), arm)
                trace = gzip.decompress(z.read(k)).splitlines()
                notes = json.loads(gzip.decompress(z.read("path-"+k)))
                for j in range(int(r["gate"])):
                    timing = notes[j][5] if isinstance(notes[j], list) else 0
                    active.append((json.loads(trace[j])["wall_us"]+timing)/1000)
            forecasts = {}
            for scale in [1.23, 2.25, 5.4]:
                ms = scale*np.array(active)+15
                forecasts[str(scale)] = dict(n=len(ms), over250=int((ms>250).sum()),
                    over500=int((ms>500).sum()), extra_ms_per_start=float(np.maximum(ms-250,0).sum()/n),
                    p50_p95_p99_max=np.quantile(ms,[.5,.95,.99,1],method="inverted_cdf").tolist())
            wins = [r for r in rows if int(r["finish175"])]
            out[arm] = dict(gate_prefix=forecasts, finishes175=len(wins),
                earliest=min((int(r["locks175"]) for r in wins), default=None),
                from_ge90=sum(int(r["digs"]) >= 90 for r in wins),
                ge90_before_gate=sum(int(r["digs"]) >= 90 and int(r["gate"]) == 161 for r in rows))
    (folder / "exposure.json").write_text(json.dumps(out, indent=2)+"\n")


if __name__ == "__main__":
    assert __debug__
    run(Path(sys.argv[1]))

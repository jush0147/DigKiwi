"""Historical starts only. Rebuild the pilot comparison with the frozen code."""
import csv
import gzip
import json
from pathlib import Path
import sys
from collect import run
from gate import impossible, low

HERE = Path(__file__).resolve().parent
ARMS = ["flux", "kite", "wide", "deep", "tempo", "stride", "swift", "sail", "dart", "shield"]


def summarize(folder):
    with (HERE / "calibration/development.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["i","arm","seed","status","locks","digs","keys","bound","gate"])
        for i in range(40):
            for arm in ARMS:
                *turns, end = map(json.loads, gzip.open(folder / f"{i:03}-{arm}.jsonl.gz"))
                assert end["seed"] == seeds[i] and end["strategy"] == arm
                n = end["pieces"]
                bound = next((j for j,m in enumerate(turns)
                              if m["upper_161"] < m["observation"]["remaining"]), n)
                stop = bound
                for j,m in enumerate(turns[:bound]):
                    o = m["observation"]
                    if not low(o):
                        break
                    if impossible(o, m["upper_161"]):
                        stop = j
                        break
                w.writerow([i, arm, seeds[i], end["status"], n, end["cleared"],
                            sum(len(m["decision"]["inputs"]) for m in turns), bound, stop])


if __name__ == "__main__":
    seeds = [r["seed"] for r in csv.DictReader(
        (HERE.parent / "neon_baseline/results/paired.csv").open()) if r["arm"] == "kite"][:40]
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    if len(sys.argv) > 2:
        run(Path(sys.argv[2]).resolve(), folder, seeds, ARMS)
    summarize(folder)

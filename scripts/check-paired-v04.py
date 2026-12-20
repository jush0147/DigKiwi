"""Recompute the release comparison from the archived blind draw, offline."""
import csv
import gzip
import subprocess
from statistics import mean

source = "2aacb7658b2fa00a87fa2a012fbad7f2eb87c980:research/convert_paired_eval/results/games_15000.csv.gz"
data = gzip.decompress(subprocess.check_output(["git", "show", source]))
arms = {name: {} for name in ("wide_v0", "wide_v2", "convert")}
for row in csv.DictReader(data.decode().splitlines()):
    games = arms[row["strategy"]]
    assert row["seed"] not in games
    games[row["seed"]] = row
seeds = set(arms["wide_v2"])
assert len(seeds) == 5000 and all(set(g) == seeds for g in arms.values())
common = {s for s in seeds if all(g[s]["status"] == "finish" for g in arms.values())}
print("common finishes", len(common))
for name, games in arms.items():
    completed = [int(r["pieces"]) for r in games.values() if r["status"] == "finish"]
    print(name, "finished", len(completed), "best", min(completed),
          "mean finished", round(mean(completed), 4),
          "mean common", round(mean(int(games[s]["pieces"]) for s in common), 4),
          "hits <=175/170/161", [sum(n <= t for n in completed) for t in (175, 170, 161)],
          "CPU seconds/start", round(mean(int(r["cpu_us"]) for r in games.values()) / 1e6, 3))

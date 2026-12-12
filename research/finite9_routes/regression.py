"""Replay the real high-stack discrepancy without accepting the wrong lock."""
import json
import subprocess
from mine import DATA, ex

games = ex.load(DATA/"games.jsonl.gz")
bad, = [g for g in games if g["finish"]=="no_action"]
assert bad["arm"]=="trained" and bad["seed"]==10478501256
run = subprocess.run(["prlimit","--cpu=20:25","--",ex.BINARY,"--rank-play",bad["task"],
                      str(bad["seed"]),"screen",DATA/"head.json"],
                     cwd=ex.ROOT,capture_output=True,text=True,check=True,timeout=70)
game=json.loads(run.stdout)
assert game["finish"]=="no_action"
assert [t["inputs"] for t in game["turns"]]==[t["inputs"] for t in bad["turns"]]
assert run.stderr==(DATA/"landing.log").read_text()
print("Rejected mismatched landing after",len(game["turns"]),"locks")

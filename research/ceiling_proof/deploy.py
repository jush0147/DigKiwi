"""Play out the 240k policy on the same four development seeds."""
import csv
import importlib.util
from pathlib import Path
out=Path(__file__).resolve().parent
prev=out.parent/"rolling_exact"
spec=importlib.util.spec_from_file_location("experiment",prev/"run.py")
exp=importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)
exp.out=out
rows=[exp.run(f"high-{i}",prev/f"base-{i}.jsonl.gz",i,"certify-high") for i in range(4)]
with (out/"deploy.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
    w.writeheader();w.writerows(rows)

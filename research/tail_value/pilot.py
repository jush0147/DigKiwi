"""Player tuning only, on the first 40 older, disjoint CPU study seeds."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "cpu_slack"))
from collect import run

if __name__=="__main__":
    seeds=json.loads((Path(__file__).resolve().parents[1]/"cpu_slack/results/draw.json").read_bytes())["seeds"][:40]
    folder=Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    run(Path(sys.argv[1]).resolve(),folder,seeds,sys.argv[3:])

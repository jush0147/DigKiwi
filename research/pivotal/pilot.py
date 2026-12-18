"""Development only. Reuse the first 24 openings of the preceding study."""
import csv
from pathlib import Path
import sys
from history import HISTORY, HERE
from zipfile import ZipFile
import json
import gzip
sys.path.insert(0,str(HERE.parent/"cpu_slack"))
from collect import run

if __name__=="__main__":
    seeds=json.loads((HISTORY/"draw.json").read_bytes())["seeds"][:24]
    folder=Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    arms=("blend","pivot","haste")
    run(Path(sys.argv[1]).resolve(),folder,seeds,arms)
    with (HERE/"results/pilot.csv").open("w",newline="") as f, ZipFile(HISTORY/"games.zip") as z:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["i","arm","seed","digs","keys"])
        for i,seed in enumerate(seeds):
            for a in ("kite","wide","surge")+arms:
                name=f"{i:03}-{a}.jsonl.gz"
                src=(folder/name).read_bytes() if a in arms else z.read(name)
                *ts,end=map(json.loads,gzip.decompress(src).splitlines())
                assert end["seed"]==seed
                d=100-ts[161]["observation"]["remaining"] if len(ts)>161 else end["cleared"]
                w.writerow([i,a,seed,d,sum(len(t["decision"]["inputs"]) for t in ts[:161])])

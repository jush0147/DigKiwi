"""New 24-seed panel; alternate all six orders across four CPU workers."""
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from pathlib import Path
import json
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"joins"))
from trial import run_models, divergence, models

weights=dict(models,set=here/"set.json")
orders=list(permutations(weights))


def play(i):
    order={a:weights[a] for a in orders[i%6]}
    seed,records,games=run_models(i,"nine-setloss-v1",here,order)
    diff={a:divergence(games[a],games["set"]) for a in models}
    print(i,*(records[a]["score"] for a in weights),flush=True)
    return dict(i=i,seed=seed,first_change=diff,**records)


if __name__=="__main__":
    (here/"games").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(play,range(24)))
    (here/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

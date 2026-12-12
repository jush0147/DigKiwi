"""Use the existing full-game runner with a separate source domain."""
from concurrent.futures import ProcessPoolExecutor
import gzip
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"joins"))
from trial import run_models, divergence, game, model

weights=dict(original=model,sorted=here/"sorted.json",ordered=here/"ordered.json")
orders=list(permutations(weights))


def regression():
    with gzip.open(here.parent/"setloss/games/00-original.gz") as f:
        h,*old=map(json.loads,f)
    env={k:v for k,v in os.environ.items() if not k.startswith("NINE_")}
    result=subprocess.check_output([game,h["args"][0],"9","0","formal","nine",model],env=env)
    assert list(map(json.loads,result.splitlines()[1:]))==old
    print("Original actions, observations and node counts reproduced",flush=True)


def play(i):
    order={a:weights[a] for a in orders[i%6]}
    seed,records,games=run_models(i,"nine-order-v1",here,order)
    diff={f"{a}-{b}":divergence(games[a],games[b]) for a,b in
          [("ordered","sorted"),("ordered","original"),("sorted","original")]}
    print(i,*(records[a]["score"] for a in weights),flush=True)
    return dict(i=i,seed=seed,first_change=diff,**records)


if __name__=="__main__":
    (here/"games").mkdir(exist_ok=True)
    regression()
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(play,range(24)))
    (here/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

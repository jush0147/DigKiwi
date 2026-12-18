"""Does the existing Exchange score add information at equal public progress?"""
import argparse
import csv
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from corpus import RESEARCH
from collect import SUFFIXES

sys.path.append(str(RESEARCH/"pivotal"))
from exchange import log_odds


def rank(pos, origins, digs, score):
    # Concordance between positives and negatives from different openings.
    # No assumption of independent suffixes and no row-level p-values.
    left, right = np.where(pos[:,None] & ~pos[None,:] & (origins[:,None]!=origins[None,:]))
    tied = digs[left]==digs[right]

    def concordance(x):
        return (x[left]>x[right]) + .5*(x[left]==x[right])

    old = concordance(score)
    return dict(hits=int(pos.sum()), comparisons=len(left), equal_digs=int(tied.sum()),
                progress_auc=float(concordance(digs).mean()), exchange_auc=float(old.mean()),
                exchange_auc_equal_digs=float(old[tied].mean()))


def run(folder):
    model = json.loads((RESEARCH/"pivotal/exchange.json").read_bytes())
    with (folder/"forks.csv").open() as f:
        outcomes = [r for r in csv.DictReader(f) if r["continuation"] in SUFFIXES]
    scores = {100:[], 120:[]}
    with gzip.open(folder/"replays.jsonl.gz") as f:
        pairs = ((r,s) for r in map(json.loads,f) for s in r["suffixes"] if s["arm"] in SUFFIXES)
        for (r,s), row in zip(pairs,outcomes,strict=True):
            assert (r["seed"],r["prefix"]["arm"],s["arm"]) == (
                row["seed"],row["source"],row["continuation"])
            for t in scores:
                o = s["moves"][t-100]["observation"]
                assert o["locked"] == t
                scores[t].append((100-o["remaining"],log_odds(o,model)))
    origins = np.array([r["seed"] for r in outcomes])
    labels = dict(gate_after140=[not r["gate"] or int(r["gate"])>140 for r in outcomes],
                  ge90=[int(r["d"])>=90 for r in outcomes],
                  **{f"le{t}":[r["status"]=="finish" and int(r["pieces"])<=t for r in outcomes]
                     for t in [170,175]})
    result = {t:{name:rank(np.array(y), origins, *np.array(values).T) for name,y in labels.items()}
              for t,values in scores.items()}
    (folder/"checkpoint.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    run(**vars(parser.parse_args()))

"""Keep v1 route losses and add one pairwise logistic comparison per improved game."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from fit import bank, features, lines, out, train
from forks import action, routes


def contrast(binary, games, starts, labels, base):
    old = routes("originals")
    batch, positions = [], []
    offset = 0
    for game in games:
        i = game["index"]
        if i in old:
            t = next(j for j,(a,b) in enumerate(zip(old[i],game["steps"]))
                     if action(a) != action(b))
            step = old[i][t]
            assert step["obs"] == game["steps"][t]["obs"]
            batch.append(dict(pieces=2,steps=[step,None]))
            positions.append(offset+t)
        offset += game["pieces"]-1
    assert len(positions)==len(old)==348 and offset==len(labels)
    _,_,scores,first,chosen,_,_ = features(binary,batch)
    ends = np.r_[starts[1:],len(base)]
    for j,a,b in zip(positions,first,np.r_[first[1:],len(scores)]):
        np.testing.assert_array_equal(base[starts[j]:ends[j]], scores[a:b])
    orig = starts[positions] + chosen - first
    demo = labels[positions]
    assert np.all(orig != demo)
    return orig,demo


if __name__=="__main__":
    games = list(map(json.loads,gzip.open(bank/"routes.jsonl.gz")))
    stats = train(Path(sys.argv[1]).resolve()/"known_window", games, contrast)
    model = ("\n".join(lines)+"\n").encode()
    stats.update(pairs=348, pair_weight=1, sha256=hashlib.sha256(model).hexdigest())
    dest = Path(sys.argv[2]) if len(sys.argv)>2 else out/"v2"
    dest.mkdir(exist_ok=True)
    (dest/"route-v2.txt").write_bytes(model)
    (dest/"fit.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(stats)

"""Check exported integer models on clustered, held-out *synthetic* continuations."""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from fit import encode, ROOT
from tail_stats import interval, REPS


def integer_correction(x, model):
    it = iter((ROOT / f"{model}.txt").read_text().splitlines())
    score = np.full(len(x), int(next(it)), dtype=np.int64)
    for _ in range(150):
        size = int(next(it))
        k, v, a, b = np.array([list(map(int, next(it).split())) for _ in range(size)]).T
        i = np.zeros(len(x), dtype=np.int32)
        for _ in range(7):
            col = k[i]
            i = np.where(col < 0, i, np.where(x[np.arange(len(x)), col] <= v[i], a[i], b[i]))
        assert np.all(k[i] == -1)
        score += v[i]
    assert next(it, None) is None
    return np.trunc(score / 1000).astype(np.int64)


def check(labels, binary, folder):
    digest = sha256()
    for i in range(300):
        digest.update(gzip.decompress((labels / f"{i:03}.gz").read_bytes()))
    assert digest.hexdigest() == json.loads((ROOT / "validation.json").read_text())["labels_hash"]
    x, group, digs, old, _, _, d12 = encode(labels, binary, range(240,300), 96)
    ids, first, n = np.unique(group, return_index=True, return_counts=True)
    assert np.all(n == 4) and np.array_equal(group, np.repeat(ids, 4))
    depth = np.where(ids % 3 == 0, 10, 6)
    trajectory = ids//1000 - 240
    assert len(set(trajectory)) == 60
    pace = ((depth + 12) * 100 + 160)//161
    original = np.rint(old * 1000).astype(np.int64)
    scores = dict(digs=digs, original=original)
    for model in ("mean", "tail"):
        scores[model] = original + integer_correction(x, model)
    selected = {k: first+np.argmax(v.reshape(-1,4), axis=1) for k,v in scores.items()}
    points = {}
    for k, indices in selected.items():
        total = digs[indices,None] + d12[indices]
        points[k] = np.column_stack((total.mean(1), (total >= pace[:,None]).mean(1),
                                       (total > pace[:,None]).mean(1)))
    labels = ("total_digs", "at_pace", "above_pace")
    out = {}
    # Resample whole games, retaining all sibling leaves and their matched draws.
    weights = np.random.default_rng(8071).multinomial(60, np.full(60, 1/60), size=REPS)
    for d, mask in [("all", depth>0), ("18", depth==6), ("22", depth==10)]:
        games = trajectory[mask]
        stats = dict(groups=int(mask.sum()), averages={}, paired={})
        for k, v in points.items():
            stats["averages"][k] = dict(zip(labels, v[mask].mean(0).tolist()))
        for a,b in (("original","digs"),("mean","original"),("tail","original"),("tail","mean")):
            delta = (points[a]-points[b])[mask]
            totals = np.zeros((60, len(labels)))
            np.add.at(totals, games, delta)
            boot = (weights @ totals)/(weights @ np.bincount(games, minlength=60))[:,None]
            stats["paired"][a+"-"+b] = dict(
                switches=int((selected[a][mask] != selected[b][mask]).sum()),
                **{k:interval(delta[:,j].mean(), boot[:,j]) for j,k in enumerate(labels)})
        out[d] = stats
    (folder / "diagnostic.json").write_text(json.dumps(out, indent=2)+"\n")


def development(labels, pilot, folder):
    # Archive the training examples separately. They contain no blind-test rows.
    with ZipFile(folder / "labels.zip", "w") as z:
        for i in range(300):
            f = f"{i:03}.gz"
            z.writestr(f, (labels/f).read_bytes())
    old = ROOT.parent / "cpu_slack/results"
    seeds = json.loads((old / "draw.json").read_bytes())["seeds"]
    with (folder / "pilot.csv").open("w", newline="") as f:
        fields = ["i", "seed", "arm", "status", "locks", "digs"]
        w = csv.DictWriter(f, fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        with (old / "paired.csv").open() as src:
            for r in csv.DictReader(src):
                if int(r["i"]) < 40 and r["arm"] in ("wide","kite","flux"):
                    w.writerow(r)
        for i, seed in enumerate(seeds[:40]):
            for arm in ("mean","lift","crest","span","surge"):
                with gzip.open(pilot / f"{i:03}-{arm}.jsonl.gz") as trace:
                    t = json.loads(trace.readlines()[-1])
                assert t["seed"] == seed and t["strategy"] == arm and t["limit"] == 161
                w.writerow(dict(i=i, seed=seed, arm=arm, status=t["status"],
                                locks=t["pieces"], digs=t["cleared"]))


if __name__ == "__main__":
    assert __debug__
    source, compiler, results = map(Path, sys.argv[1:4])
    check(source, compiler, results)
    if len(sys.argv) == 5:
        development(source, Path(sys.argv[4]), results)

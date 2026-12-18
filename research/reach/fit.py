"""Learn 14-lock continuation values from previously completed games."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
BETA = 0.65


def encode(binary, observations):
    def part(rows):
        data = ''.join(json.dumps(o, separators=(',', ':'))+'\n' for o in rows)
        lines = subprocess.check_output([binary], input=data, text=True).splitlines()
        assert len(lines) == len(rows)
        return list(map(json.loads, lines))
    with ThreadPoolExecutor(4) as pool:
        groups = list(pool.map(part, [observations[i::4] for i in range(4)]))
    return [groups[i % 4][i // 4] for i in range(len(observations))]


def samples(label):
    folder = HERE.parent / label / "results"
    with ZipFile(folder / "games.zip") as z:
        for file in sorted(z.namelist()):
            if not file[0].isdigit():
                continue
            *turns, end = map(json.loads, gzip.decompress(z.read(file)).splitlines())
            for t in range(6 + int(file[:3]) % 2, min(137, len(turns)), 2):
                o = turns[t]["observation"]
                if o["remaining"] <= 14 or o["hold"] is None:
                    continue
                future = 100 - end["cleared"] if t+14 >= len(turns) else turns[t+14]["observation"]["remaining"]
                yield o, o["remaining"] - future, end["seed"]


def build(binary, temp, label):
    rows, seeds, skipped = [], set(), 0
    buf = []
    def flush():
        nonlocal skipped
        encoded = encode(binary, [o for o,_,_ in buf])
        for x, (_,y,seed) in zip(encoded,buf,strict=True):
            seeds.add(seed)
            if x is None:
                skipped += 1
            else:
                rows.append([y,*x])
        buf.clear()
    for item in samples(label):
        buf.append(item)
        if len(buf)==8192:
            flush()
            print(label,len(rows),flush=True)
    if buf:
        flush()
    data = np.array(rows,dtype='<i4')
    np.save(temp / f'{label}.npy',data)
    return dict(used=len(rows),skipped=skipped,seeds=len(seeds),
                digest=sha256(data.tobytes()).hexdigest()),seeds


def export(model, scale, offset, path):
    # Store thresholds exactly for integer inputs and increments in millionths.
    lines = [str(round((model._baseline_prediction.item()*scale+offset)*1e6))]
    for tree, in model._predictors:
        lines.append(str(len(tree.nodes)))
        for n in tree.nodes:
            if n["is_leaf"]:
                lines.append(f'-1 {round(n["value"]*scale*1e6)} 0 0')
            else:
                lines.append(f'{n["feature_idx"]} {int(np.floor(n["num_threshold"]))} {n["left"]} {n["right"]}')
    path.write_text('\n'.join(lines)+'\n')


def train(binary, temp, out):
    out.mkdir(exist_ok=True,parents=True)
    stats, known = {}, set()
    labels = ["tail_value","pivotal","cpu_slack"]
    for label in labels:
        stats[label], seeds = build(binary,temp,label)
        assert known.isdisjoint(seeds)
        known.update(seeds)
    data = np.vstack([np.load(temp / f'{label}.npy') for label in labels[:2]])
    test = np.load(temp / "cpu_slack.npy")
    x,y = data[:,1:], data[:,0]
    z,v = test[:,1:], test[:,0]
    pred = {"constant":np.full(len(v),y.mean()), "frontier":-z[:,120]/1000}
    for name in ("mean","moment"):
        tilt = name=="moment"
        model = HistGradientBoostingRegressor(
            loss="poisson" if tilt else "squared_error", learning_rate=.085,
            max_iter=180, max_depth=7, max_leaf_nodes=23, min_samples_leaf=100,
            l2_regularization=5.,random_state=816,early_stopping=False)
        model.fit(x, np.exp(BETA*(y-7.5)) if tilt else y)
        scale,offset = (1/BETA,7.5) if tilt else (1.,0.)
        pred[name] = model._raw_predict(z).ravel()*scale+offset
        export(model,scale,offset,out/f"{name}.txt")
    pred["mix"] = (pred["mean"]+pred["moment"])/2
    for name,p in pred.items():
        stats[name] = dict(auc9=float(roc_auc_score(v>=9,p)),auc10=float(roc_auc_score(v>=10,p)),
                           sd=float(np.std(v-p)),top_decile=float(v[np.argsort(-p,kind="stable")[:len(v)//10]].mean()))
    (out/"training.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(stats)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("binary","temp","out"):
        p.add_argument(a,type=Path)
    train(**vars(p.parse_args()))

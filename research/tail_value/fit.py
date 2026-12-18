"""Fit paired models on historical leaves. Keep all siblings in the same split."""
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import sys
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from scipy.special import logsumexp

ROOT = Path(__file__).resolve().parent
TEMPERATURE = 1.25


def encode(labels, binary, indices, count):
    rows, values = [], []
    for i in indices:
        with gzip.open(labels / f"{i:03}.gz") as f:
            for line in f:
                group, depth, digs, a, hand, mask, holes, cost, rollouts = json.loads(line)
                rows.append([group, depth, digs, cost, a, hand, mask, holes])
                assert len(rollouts) == count
                values.append(rollouts)
    raw = "".join(json.dumps(r[4:])+"\n" for r in rows)
    features = subprocess.check_output([binary, "encode"], input=raw.encode())
    X = np.array(list(map(json.loads, features.splitlines())), dtype=np.int32)
    group, depth, digs, cost = np.array([row[:4] for row in rows]).T
    assert np.array_equal(X[:, 0], cost + digs*1000)
    y = np.array(values)
    z = y[:, :, 2] / 1000
    mean = z.mean(axis=1)
    high = (logsumexp(TEMPERATURE*z, axis=1) - np.log(count))/TEMPERATURE
    return X, group, digs, -cost/1000, mean, high, y[:, :, 1]


def export(name, model, x):
    """Integer split thresholds and predictions in millionths of one dig."""
    base = round(model._baseline_prediction.item() * 1e6)
    result = np.full(len(x), base, dtype=np.int64)
    data = [str(base)]
    for t, in model._predictors:
        tree = []
        for n in t.nodes:
            if n["is_leaf"]:
                tree.append((-1, round(n["value"]*1e6), 0, 0))
            else:
                tree.append((int(n["feature_idx"]), int(np.floor(n["num_threshold"])),
                             int(n["left"]), int(n["right"])))
        data.append(str(len(tree)))
        data.extend(" ".join(map(str, node)) for node in tree)
        idx = np.zeros(len(x), dtype=np.int32)
        v, t0, a, b = np.array(tree).T
        for _ in range(8):
            k = v[idx]
            idx = np.where(k<0, idx, np.where(x[np.arange(len(x)), k]<=t0[idx], a[idx], b[idx]))
        assert (v[idx] == -1).all()
        result += t0[idx]
    scores = result/1e6
    assert np.max(abs(scores-model.predict(x))) < 0.0001
    (ROOT / f"{name}.txt").write_text("\n".join(data)+"\n")
    return scores


def evaluate(group, scorer, mean, high, actual):
    # Uniform over positions. The teacher knows a sampled suffix and evaluates
    # several moves in one block, so these metrics do not measure live odds.
    _, starts, sizes = np.unique(group, return_index=True, return_counts=True)
    by = {k: [] for k in scorer}
    for i,n in zip(starts, sizes):
        for k,score in scorer.items():
            by[k].append(i+np.argmax(score[i:i+n]))
    out = {}
    for k, idx in by.items():
        utility = high[idx]
        score = scorer[k]
        err = high-score
        out[k] = dict(mean_value=float(mean[idx].mean()), high_value=float(utility.mean()),
                      actual_digs=float(actual[idx].mean()),
                      error_sd=float(err.std()),
                      hits={str(t):float((actual[idx] >= t).mean()) for t in [10,11,12,13,14,15]},
                      switches=int(np.sum(np.array(idx) != by["flux"])))
    return out


def train(labels, binary):
    X, _, _, _, m, h, _ = encode(labels, binary, range(240), 24)
    x, group, digs, score, mean, high, d12 = encode(labels, binary, range(240,300), 96)
    results = dict(numpy=np.__version__, sklearn=sklearn.__version__, train=len(X), test=len(x),
                   test_positions=len(np.unique(group)), tilt=TEMPERATURE)
    scores={"digs":digs.astype(float), "flux":score}
    for name, target in [("mean", m), ("tail", h)]:
        # Residual training against the exact frozen heuristic.
        model = HistGradientBoostingRegressor(max_iter=150, learning_rate=.085, max_leaf_nodes=23,
                  max_depth=7, min_samples_leaf=45, l2_regularization=1., early_stopping=False,
                  random_state=13)
        model.fit(X, target + X[:, 0]/1000 - 6)
        scores[name] = score + export(name, model, x)
    results["metrics"] = evaluate(group, scores, digs + mean, digs + high, digs[:, None]+d12)
    results["labels_hash"] = hashlib.sha256(b"".join(
        gzip.decompress((labels / f"{i:03}.gz").read_bytes()) for i in range(300))).hexdigest()
    (ROOT / "validation.json").write_text(json.dumps(results, indent=2)+"\n")
    print(json.dumps(results))


if __name__ == "__main__":
    train(Path(sys.argv[1]), sys.argv[2])

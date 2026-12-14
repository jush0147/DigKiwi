"""Inspect ReLU6 activations and single-unit ablations on archived public states."""

import json
import sys
from pathlib import Path

import numpy as np
from brain import parent_weights

L = parent_weights().decode().splitlines()


def block(i, j):
    return np.array([list(map(float, s.split())) for s in L[i:j]])


x, y, v = block(6, 471), block(471, 536), block(537, 538)[0]
r = [json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines()]
a = np.zeros((len(r), 465))
a[:, 0] = 1
for i, (bits, dense) in enumerate(r):
    a[i, 1 + np.array(bits)[np.array(bits) < 374]] = 1
    a[i, 375:] = np.clip((dense - block(1, 2)[0]) * block(2, 3)[0], -3, 3)


def sat(z):
    return z / (1 + abs(z) / 5.0)


def predict(X, Y):
    h1 = np.clip(a @ X, 0, 6)
    h2 = np.clip(h1 @ Y[1:] + Y[0], 0, 6)
    return h1, h2, sat(h2 @ v + float(L[536]))


h, k, z = predict(x, y)


def ablate(layer, i):
    X, Y = x.copy(), y.copy()
    if layer == 1:
        X[:, i] = 0
    else:
        Y[:, i] = 0
    return np.abs(z - predict(X, Y)[2])


if __name__ == "__main__":
    print("residual", np.percentile(z, [0, 10, 50, 90, 100]))
    for layer, U in enumerate((h, k), 1):
        print(
            "layer unit active_pct capped_pct mean_activation ablation_mae ablation_max"
        )
        for j in sorted(range(U.shape[1]), key=lambda i: ablate(layer, i).mean()):
            m = U[:, j]
            e = ablate(layer, j)
            print(
                layer,
                j,
                round(100 * (m > 0).mean(), 1),
                round(100 * (m >= 6).mean(), 1),
                round(m.mean(), 3),
                round(e.mean(), 6),
                round(e.max(), 5),
            )

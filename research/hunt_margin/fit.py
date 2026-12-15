"""Fit the frozen 1234567 demonstrations. Never invoked by digkiwi-hunt."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy import optimize, sparse

DATA = Path(__file__).with_name("training.jsonl")
SPARSE, DENSE = 1591, 90
HIDDEN = 128
BAND = 10


def encode(row):
    """Selected V6 sparse features describing the stack above the garbage."""
    stack = row["rows"][row["g"]:]
    bits = np.zeros(249)
    heights = np.zeros(10, dtype=int)
    for i, mask in enumerate(stack):
        for x in range(10):
            if mask & (1 << x):
                heights[x] = i + 1
                if i < 8:
                    bits[10 * i + x] = 1
    bits[166 + "IOTSZJL".index(row["hold"])] = 1
    for x, delta in enumerate(np.clip(np.diff(heights), -3, 3)):
        bits[186 + 7 * x + 3 + delta] = 1
    return bits


def proxy_rows(demo, tail):
    """If a beam would dig past the visible rows, approximate a leaf by
    stacking the remaining shapes flat without completing another line.
    These are the only three shapes needed in this demonstration.
    """
    flat = {"Z": [6, 3], "S": [3, 6], "I": [15]}
    extra = []
    for t, start in enumerate(demo[:tail], 1):
        end = t + 6 + ((t + 1) % 7 == 0)
        boundary = start["rem"] - start["g"]
        if demo[end - 1]["rem"] >= boundary:
            continue
        j = next(k for k in range(t, end) if demo[k]["rem"] < boundary)
        last = demo[j - 1]
        g = last["g"]
        stack = last["rows"][g:g + 8]
        hole = (1023 ^ last["rows"][g - 1]).bit_length() - 1
        for step in demo[j:end]:
            shape = flat[step["action"][0]]
            choices = []
            for x in range(11 - max(shape).bit_length()):
                height = max([0] + [
                    i - dy + 1 for i, row in enumerate(stack)
                    for dy, mask in enumerate(shape) if row & (mask << x)
                ])
                new = stack.copy()
                for dy, mask in enumerate(shape):
                    new[height + dy] |= mask << x
                if 1023 not in new:
                    choices.append((sum(i * m.bit_count() for i, m in enumerate(new)), x, new))
            stack = min(choices)[2]
            row = dict(g=0, rows=stack, hold=step["hold"], rem=last["rem"], exclude=hole)
            if row not in extra:
                extra.append(row)
    return extra


def initialize(demo, path):
    # Endgame search takes over when all remaining garbage is visible.
    tail = next(r["t"] for r in demo if r["rem"] == r["g"])
    # Include states out to the final pre-endgame beam horizon.
    end = tail + 5 + (tail % 7 == 0)
    states = demo[1:end] + proxy_rows(demo, tail)
    patterns = np.array([encode(row) for row in states])
    bands = np.array([row["rem"] // BAND for row in states])
    levels = 1 + max(bands)
    neurons = HIDDEN - (levels - 1)

    # Merge nearby patterns with low Hamming distance in the same band.
    # A merged unit ignores bits on which its two exemplars disagree.
    pairs = sorted(
        (np.abs(patterns[i] - patterns[j]).sum(), i, j)
        for i in range(end - 1) for j in range(max(0, i - 6), i)
        if bands[i] == bands[j] and bands[i] > 0
    )
    groups, used = [], set()
    for _, i, j in pairs:
        if len(groups) == len(states) - neurons:
            break
        if i not in used and j not in used:
            groups.append([i, j])
            used.update((i, j))
    groups.extend([i] for i in range(len(states)) if i not in used)
    assert len(groups) == neurons
    weights = np.array([2 * patterns[group].mean(axis=0) - 1 for group in groups])
    weights[:, 80:166] = 0
    weights[:, 173:186] = 0
    biases = np.array([1 - patterns[group[0]] @ w for w, group in zip(weights, groups)])
    garbage = np.array([min(states[k]["g"] for k in group) for group in groups])
    for unit, group in enumerate(groups):
        row = states[group[0]]
        if "exclude" in row:
            weights[unit, 90 + row["exclude"]] = -1

    # V6 text layout. The last levels-1 units gate the score by remaining lines.
    linear = np.zeros(DENSE)
    linear[[0, 3, 7, 23, 49, 30, 37, 43, 28]] = np.array(
        [2.1, .04, .04, 1.3, .04, .1, .05, .025, .38]
    ) * .08
    linear[0] *= 20
    with path.open("x") as out:
        def emit(*values):
            print(" ".join("%.9g" % v for v in values), file=out)

        print("SPATIAL_VAL_V6", patterns.shape[1], DENSE, HIDDEN, levels, file=out)
        emit(50, 5, *np.zeros(88))
        emit(.05, .5, *np.ones(88))
        emit(0)
        emit(*np.zeros(patterns.shape[1]))
        emit(*linear)
        emit(*(2 * biases + (5 - garbage) * .125 - 1),
             *[6 * (51 - i * BAND) for i in range(1, levels)])
        for row in weights.T:
            emit(*(row * 2), *np.zeros(levels - 1))
        emit(*np.zeros(neurons), *np.full(levels - 1, 120))
        emit(*np.full(neurons, .25), *np.zeros(levels - 1))
        for _ in range(2, DENSE):
            emit(*np.zeros(HIDDEN))
        emit(0, *np.full(levels - 1, -6))
        one_hot = np.eye(levels)
        for group in groups:
            emit(*one_hot[bands[group[0]]])
        for i in range(1, levels):
            emit(*(one_hot[i] - one_hot[i - 1]))
        emit(93750)
        emit(*np.full(levels, -100000))
    return neurons


def optimize_linear(deltas, previous):
    """L2-regularized squared hinge loss on differences between beam leaves."""
    scale = np.ones(SPARSE + DENSE)
    scale[40:90] = 0
    dense = scale[SPARSE:]
    if previous is None:
        dense[:] = 1 / np.maximum(1, np.std(deltas[:, SPARSE:], axis=0))
        dense[:3] = 0
        dense[3:] *= .12
        dense[[7, 20, 21, 22, 48]] = 0
        offset, penalty, iterations, tol = .035, 20, 140, 1e-10
    else:
        dense[:] = 0
        dense[23:46] = .17
        dense[[30, 37, 38]] = .075
        offset, penalty, iterations, tol = .022 - deltas @ previous, 8, 120, 1e-11
    matrix = sparse.csr_matrix(deltas * scale)
    transpose = matrix.T.tocsr()

    def loss(w):
        error = np.maximum(0, offset - matrix @ w)
        return (error @ error * penalty + w @ w * .5,
                w - 2 * penalty * (transpose @ error))

    result = optimize.minimize(
        loss, np.zeros(len(scale)), jac=True, method="L-BFGS-B",
        options={"maxiter": iterations, "ftol": tol},
    )
    update = result.x * scale
    if previous is not None:
        return previous + update
    update[SPARSE + np.array([7, 23, 30])] += [.001, .012, .001]
    return update


def fit_rounds(probe, path, mode, rounds):
    deltas = []
    refine = mode != "self"
    for epoch in range(rounds):
        with DATA.open() as data:
            output = subprocess.check_output([probe, path, mode], stdin=data)
        hard = set()
        for turn, features, top, g in map(json.loads, output.splitlines()):
            vectors = np.zeros((len(top), SPARSE + DENSE))
            for v, (active, dense) in zip(vectors, features, strict=True):
                v[active] = 1
                v[SPARSE:] = dense
            for j, other in enumerate(top[1:], 1):
                gap = other[-1] - top[0][-1]
                if gap < 500:
                    continue
                if refine:
                    # Contrast digging and non-digging root placements.
                    if (other[1] == g - 1) == (top[0][1] == g - 1):
                        continue
                elif other[1] == top[0][1]:
                    continue
                if gap <= 1000:
                    hard.add(turn)
                if epoch == 0 or gap <= 1003:
                    deltas.append(vectors[j] - vectors[0])
        print(mode, epoch, "pairs", len(deltas), "close turns", len(hard), flush=True)
        if refine and not hard:
            break
        lines = path.read_text().splitlines()
        previous = np.fromstring(" ".join(lines[4:6]), sep=" ") if refine else None
        w = optimize_linear(np.array(deltas), previous)
        header = lines[0].split()
        size = int(header[1])
        if size < SPARSE:
            # Expand the prototype model to fit all sparse linear features.
            header[1] = str(SPARSE)
            lines[0] = " ".join(header)
            lines[7 + size:7 + size] = [" ".join(["0"] * HIDDEN)] * (SPARSE - size)
        lines[4] = " ".join("%.8g" % v for v in w[:SPARSE])
        lines[5] = " ".join("%.8g" % v for v in w[SPARSE:])
        path.write_text("\n".join(lines) + "\n")


def disambiguate(path, neurons):
    # Hard negative observed during fitting. A proxy also fired for this
    # contour with S held and the visible top hole in column 3 (zero-based).
    lines = path.read_text().splitlines()
    weights = np.loadtxt(lines[7:7 + 249])
    bias = np.fromstring(lines[6], sep=" ")
    contour = encode(dict(g=0, rows=[127, 49], hold="S"))
    nearest = np.argmax((bias + contour @ weights)[:neurons])
    feature = 90 + 3
    weights[feature, nearest] = -2
    lines[7 + feature] = " ".join("%.8g" % v for v in weights[feature])
    path.write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path, help="compiled mine.rs")
    parser.add_argument("output", type=Path, help="new model file (must not exist)")
    args = parser.parse_args()
    demo = list(map(json.loads, DATA.read_text().splitlines()))
    neurons = initialize(demo, args.output)
    fit_rounds(args.probe.resolve(), args.output, "self", 10)
    fit_rounds(args.probe.resolve(), args.output, "demo", 18)
    disambiguate(args.output, neurons)
    fit_rounds(args.probe.resolve(), args.output, "alt", 12)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output)


if __name__ == "__main__":
    main()

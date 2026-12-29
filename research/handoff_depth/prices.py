"""Audit #350's follow-up. Run with a fixed exits.tsv.gz. No learned policy."""

import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
import lzma
import numpy as np
from cover import read, matrix, union, solve


def main(src):
    price = defaultdict(dict)
    order = []
    for line in gzip.open(src, "rt"):
        w, k, d, n, m, x, y = line.rstrip("\n").split("\t")
        j = int(w)
        if not price[j]:
            order.append(j)
        assert k not in price[j] and bool(x) == bool(y)
        cost = np.array(list(map(int, x.split(",")))) if x else None
        if cost is not None:
            assert len(cost) == len(y.split(",")) == 16
        price[j][k] = (int(d), int(n), int(m), cost)
    assert len(order) == 240
    with lzma.open("evidence/states.xz") as f:
        states = list(map(json.loads, f))
    choices = {}
    height = Counter()
    attr = Counter()
    forced = Counter()
    partial = Counter()
    for j, a, z, ps, boards in read():
        m = matrix(z["q"], ps, boards)
        old = z["old"]
        indices = [old] + [i for i in range(len(boards)) if i != old]
        levels = [
            max(i + 1 for i, r in enumerate(states[ix][0]) if r) for ix in z["ids"]
        ]
        low = [i for i in indices if levels[i] <= 6]
        attr["total"] += len(indices)
        attr["short"] += len(low)
        attr["no_short"] += not low
        attr["old_high"] += old not in low
        attr["has_high"] += len(indices) != len(low)
        for name, ms in m.items():
            v = union(ms)
            loss = v & ~union(ms[i] for i in low)
            partial[name, "affected"] += bool(loss)
            partial[name, "miss"] += loss.bit_count()
            partial[name, "all"] += v.bit_count()
            if loss and name in ("D", "DD"):
                print(
                    "loss",
                    j,
                    a["tag"],
                    name,
                    [k for k in range(loss.bit_length()) if loss >> k & 1],
                    [i for i, v0 in enumerate(ms) if v0 & loss],
                )
                assert z["n"] == 9
            if name in ("D", "DD", "pace", "all"):
                k = len(solve(ms)[0])
                r = 0 if ms[old] == v else len(solve([u & ~ms[old] for u in ms])[0])
                forced[name, "all"] += r + 1 > k
                if j in price:
                    forced[name, "sample"] += r + 1 > k
        if j not in price:
            continue
        W = price[j]
        assert list(W) == ["kept"] + [f"b{i}" for i in range(1, len(indices))] + [
            "wide"
        ]
        wd, n, _, wc = W["wide"]
        assert wc is not None and n == z["n"]
        scores = {}
        for i, (k, (d, n, mask, cost)) in zip(
            indices, list(W.items())[:-1], strict=True
        ):
            assert d == 7 and n == z["n"] and mask == m["D"][i]
            assert (cost is not None) == (i in low)
            height[levels[i], i in low] += 1
            if cost is not None:
                # Integer numerator, common denominator 16,000.
                scores[i] = int((d - wd) * 16000 + wc.sum() - cost.sum())
        assert old in low
        trial = {}
        goals = {"D": m["D"], "DD": m["DD"]}

        def rank(i, kind):
            if kind == "count":
                return 9 * m["by2"][i].bit_count() + m["DD"][i].bit_count()
            return goals[kind][i].bit_count()

        for kind in ["D", "DD", "count"]:
            full = max(indices, key=lambda i: rank(i, kind))
            seen = max(low, key=lambda i: rank(i, kind))
            trial[kind] = [
                full,
                seen,
                scores.get(full),
                scores[seen],
                rank(full, kind) - rank(seen, kind),
            ]
        # Replicate the split-future choice on priced rows only.
        prices = [v[3] for k, v in W.items() if k != "wide" and v[3] is not None]
        cv = 0
        for fold in (0, 1):
            pick = min(prices, key=lambda c: c[fold::2].sum())
            test = slice(1 - fold, None, 2)
            cv += int(wc[test].sum() - pick[test].sum() + (7 - wd) * 8000)
        choices[j] = [old, scores[old], cv, len(indices), len(low), trial]
    assert set(order) == set(choices)
    print("population", sorted(attr.items()))
    for name in m:
        print(name, [partial[name, t] for t in ("all", "miss", "affected")])
    print("forced", sorted(forced.items()))
    print("sample", sorted(height.items()))
    print("partial worlds", sum(v[3] != v[4] for v in choices.values()))
    with open("target/price-records", "w") as file:
        for j in order:
            print(json.dumps([j, choices[j]], separators=(",", ":")), file=file)
    boot = np.random.default_rng(1).integers(0, len(order), (10000, len(order)))
    base = np.array([choices[j][1] for j in order]) / 16000

    def report(v):
        return [
            round(float(x), 6)
            for x in (v.mean(), *np.percentile(v[boot].mean(axis=1), [2.5, 97.5]))
        ]

    for metric in ["old", "D", "DD", "count", "cv"]:
        vals = []
        swaps = []
        missing = []
        lost = []
        for j in order:
            i, kept, cv, _, _, t = choices[j]
            if metric == "old":
                vals.append(kept)
            elif metric == "cv":
                vals.append(cv)
            else:
                full, short, x, y, loss = t[metric]
                vals.append(y)
                if short != i:
                    swaps.append(j)
                if x is None:
                    missing.append(j)
                if loss:
                    lost.append(j)
        d = np.array(vals) / 16000
        print(
            metric,
            "Wide",
            report(d),
            "kept",
            report(d - base),
            "changed",
            len(swaps),
            "failed",
            len(missing),
            missing,
            "lost",
            len(lost),
        )


if __name__ == "__main__":
    assert Path(sys.argv[1]).is_file()
    main(sys.argv[1])

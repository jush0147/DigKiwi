"""Descriptive matched comparisons. Positive means recovery by adding the lost endpoint."""

from collections import Counter, defaultdict
from itertools import combinations
from data import histories
import json
import numpy as np


def stats(gain):
    return (
        len(gain),
        round(float(gain.mean()), 5),
        round(float(np.median(gain)), 5),
        int((gain > 0).sum()),
        int((gain < 0).sum()),
    )


def main():
    records = list(map(json.loads, open("target/pairs")))
    values = np.full((len(records), 2, 6, 2, 2), np.nan)
    for i, line in enumerate(open("target/prices")):
        salt, w, sample, side, paid, raw = line.rstrip("\n").split("\t")
        w, t, b = map(int, (w, sample, side))
        assert int(salt) == 32000000 + w * 10 + t
        assert i % 12 == 2 * t + b and records[i // 12][0] == w
        values[i // 12, b, t] = (
            np.array([list(map(int, v.split(","))) for v in (paid, raw)]).T / 1000
        )
    assert not np.isnan(values).any()
    print(
        "groups",
        len(records),
        "prices",
        values.size // 2,
        "same hold",
        sum(pair[0][1][2] == pair[1][1][2] for w, j, h, pair in records),
    )
    mask = Counter()
    buckets = defaultdict(list)
    for i, (w, j, h, pair) in enumerate(records):
        x = int(h[7])
        mask[tuple((m >> x) & 1 for a, v, m in pair)] += 1
        buckets[pair[1][0]].append(i)
    print("immediate", sorted(mask.items()))
    paths = histories()
    step = np.array(
        [
            next(
                i + 1
                for i, (a, b) in enumerate(
                    zip(paths[pair[0][0]][2], paths[pair[1][0]][2], strict=True)
                )
                if a != b
            )
            for _, _, _, pair in records
        ]
    )
    print("split at lock", sorted(Counter(step.tolist()).items()))
    with open("target/details", "w") as out:
        for mode in range(2):
            x = values[:, :, :, :, mode]
            d = x[:, 0] - x[:, 1]
            half = d.reshape(len(d), 2, -1).mean(axis=2)
            switch = half[:, ::-1] > 0
            earned = (switch * half).mean(axis=1)
            gain = d.mean(axis=(1, 2))
            print(
                "channel",
                mode,
                "kept",
                round(float(x[:, 0].mean()), 5),
                "lost",
                round(float(x[:, 1].mean()), 5),
            )
            print(
                "always switch",
                stats(gain),
                "agree",
                int((half.prod(axis=1) > 0).sum()),
                "fold choices",
                int(switch.sum()),
            )
            print(
                "split",
                stats(earned),
                "choose and test on same",
                round(float(np.maximum(gain, 0).mean()), 5),
            )
            print(
                "restore 2770 only",
                stats(gain[buckets[2770]]),
                stats(earned[buckets[2770]]),
            )
            print(
                "by lost history",
                [
                    (a, stats(gain[ix]), stats(earned[ix]))
                    for a, ix in sorted(buckets.items())
                ],
            )
            ix = np.array([pair[1][0] for _, _, _, pair in records])
            safe = np.array(
                [
                    not ((p[0][2] >> int(h[7])) & 1 and not (p[1][2] >> int(h[7])) & 1)
                    for w, j, h, p in records
                ]
            )
            gain_by_id = []
            for a in sorted(buckets):
                gain_by_id.append((a, round(float((earned * (ix == a)).mean()), 5)))
            print(
                "one added to all",
                gain_by_id,
                "safe total",
                round(float((earned * safe).mean()), 5),
            )
            selection = []
            chosen = np.zeros_like(half)
            for fold in range(2):
                pick = max(
                    sorted(buckets),
                    key=lambda a: np.maximum(half[ix == a, 1 - fold], 0).sum(),
                )
                chosen[:, fold] = (ix == pick) * switch[:, fold] * half[:, fold]
                selection.append(pick)
            print(
                "fit one from training half", selection, round(float(chosen.mean()), 5)
            )
            # Diagnostic deletion of each complete history group from the panel.
            print(
                "leave one group out",
                [(a, round(float(earned[ix != a].mean()), 5)) for a in sorted(buckets)],
            )
            print("by split lock", [(k, stats(earned[step == k])) for k in (5, 6)])
            # Post-hoc stress check across all balanced partitions.
            all_tests = {}
            for fold in combinations(range(6), 3):
                other = tuple(t for t in range(6) if t not in fold)
                all_tests[fold] = (d[:, fold, :].mean(axis=(1, 2)) > 0) * d[
                    :, other, :
                ].mean(axis=(1, 2))
            costs = np.array(
                [
                    (pay + all_tests[tuple(t for t in range(6) if t not in fold)]) / 2
                    for fold, pay in all_tests.items()
                    if 0 in fold
                ]
            )
            roll = costs.mean(axis=1)
            assert len(roll) == 10 and np.allclose(costs[0], earned)
            print(
                "ten splits min mean max",
                *[round(float(f(roll)), 5) for f in (min, np.mean, max)],
            )
            print("all splits", stats(costs.mean(axis=0)))
            # Keep all six previews of one world together when summarizing.
            for i, (w, j, h, pair) in enumerate(records):
                print(
                    mode,
                    w,
                    pair[1][0],
                    *(round(float(t), 6) for t in (*half[i], gain[i], earned[i])),
                    file=out,
                )


if __name__ == "__main__":
    main()

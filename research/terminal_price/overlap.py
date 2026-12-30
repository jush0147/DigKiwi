"""Stop the old policy as soon as all relevant signals are visible."""

import numpy as np
from collections import Counter, defaultdict
from fixed import legacy
from preserve import prior
from tree import pieces, WORDS


def first(path):
    d = 0
    for k, (_, dig, _, g, _) in enumerate(path, 1):
        d += dig
        if k >= 3 and d + g >= 8:
            return k, g == 9
    raise AssertionError


def cover(masks):
    target = 0
    for m in masks:
        target |= m
    reach = {0}
    for k in range(1, 11):
        reach = {v | m for v in reach for m in masks}
        if target in reach:
            return target, k


def measure():
    j, i, d = [np.load("target/" + s + ".npy") for s in ("j", "i", "d")]
    data = pieces()
    original = legacy()
    previous = prior()
    ways = defaultdict(dict)
    lookup = {}
    for index, (a, w, m) in enumerate(
        zip(j.tolist(), i.tolist(), d.tolist(), strict=True)
    ):
        ref = original[w]
        if ref < 0:
            continue
        p = data[ref][2]
        until, _ = first(p)
        if p[:until] == data[a][2][:until]:
            ways[w][a] = m
            lookup[w, a] = index
    assert len(ways) == 7256
    from shelves import allocate

    chosen = allocate(ways, data, previous, first)
    result = defaultdict(Counter)
    hist = Counter()
    samples = {}
    prefixes = set()
    records = []
    policy = []
    for w, options in sorted(ways.items()):
        ref = original[w]
        path = data[ref][2]
        cut, z = first(path)
        prefixes.add(str(path[:cut]))
        masks = set(options.values())
        target, k = cover(masks)
        for x in range(10):
            if x == w % 10:
                continue
            choice = next(
                a
                for a, m in sorted(options.items())
                if a in chosen and (m >> x & 1) == (target >> x & 1)
            )
            policy.append(lookup[w, choice] * 9 + x - int(x > w % 10))
        best = max(x.bit_count() for x in masks)
        assert previous[w] & ~options[ref] == 0 and options[ref] & ~target == 0
        hist[k] += 1
        if k not in samples:
            samples[k] = (
                WORDS[w // 1000],
                str(w % 1000).zfill(3),
                cut,
                int(ref),
                sorted(masks),
            )
        result[cut, z].update(
            dict(
                worlds=1,
                old=int(previous[w]).bit_count(),
                suffix=options[ref].bit_count(),
                one=best,
                live=target.bit_count(),
                improved=int(target != previous[w]),
            )
        )
        records.append(
            (
                w,
                ref,
                cut,
                z,
                int(previous[w]),
                options[ref],
                best,
                target,
                k,
                len(options),
            )
        )
    with open("target/window", "w") as out:
        for r in records:
            print(*r, file=out)
    np.save("target/window.npy", np.array(policy))
    print(
        "prefixes", len(prefixes), "used", len(set(j[np.array(policy) // 9].tolist()))
    )
    for key, v in sorted(result.items()):
        print(key, dict(v))
    print("all", dict(sum(result.values(), Counter())))
    print("minimum S histories", sorted(hist.items()))
    print("witness", samples[max(hist)])


if __name__ == "__main__":
    measure()

"""Global inventory cost per physical history to S, after the old reveal."""

from collections import Counter, defaultdict
from itertools import combinations


def allocate(ways, data, previous, first):
    groups = defaultdict(set)
    seen = set()
    for w, options in ways.items():
        path = data[next(iter(options))][2]
        until, _ = first(path)
        groups[str(path[:until]), w // 100 % 10].add(w)
    pools = Counter()
    tables = []
    for (path, s), worlds in sorted(groups.items()):
        ids = sorted({j for w in worlds for j in ways[w]})
        assert not seen.intersection(ids)
        pools[len(ids)] += 1
        seen.update(ids)
        options = []
        for k in range(1, len(ids) + 1):
            for keep in combinations(ids, k):
                scored = 0
                lost = 0
                for w in worlds:
                    match = [ways[w][j] for j in keep if j in ways[w]]
                    if not match:
                        break
                    mask = 0
                    for v in match:
                        mask |= v
                    scored += mask.bit_count()
                    lost += (int(previous[w]) & ~mask).bit_count()
                else:
                    options.append((keep, scored, lost))
        tables.append(options)
    print("by prefix and S", len(groups), sorted(pools.items()), "histories", len(seen))
    with open("target/inventory", "w") as out:
        for preserve in (False, True):
            dp = {0: (0, ())}
            for group in tables:
                nxt = {}
                for held, (val, prev) in dp.items():
                    for keep, scored, lost in group:
                        if preserve and lost:
                            continue
                        at = held + len(keep)
                        nxt[at] = max(
                            nxt.get(at, (-1, ())), (val + scored, prev + keep)
                        )
                dp = nxt
            print("preserve", preserve, [(k, v[0]) for k, v in sorted(dp.items())])
            for k, (score, ids) in sorted(dp.items()):
                print(int(preserve), k, score, *sorted(ids), file=out)
            n = min(k for k, v in dp.items() if v[0] == dp[len(seen)][0])
            print("full minimum", n)
    return set(dp[n][1])

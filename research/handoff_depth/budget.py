"""Exact global budget tradeoff. No distribution sampled."""

from collections import Counter, defaultdict
from itertools import combinations
import json
from cover import read, matrix, union, bits
from score import q, f


def menus(M, ps, a):
    # A subset of a dominated menu can be replaced by a subset of these.
    whole = M["pace"]
    unique = sorted(set(whole))
    frontier = [
        whole.index(m) for m in unique if not any(m != r and m | r == r for r in unique)
    ]
    frontier.sort()
    u = union(M["D"])
    s, t, last = map(int, a["garbage"][4:7])
    mult = 7 // len(ps)
    factor = mult * f(s) * f(t) * f(last)

    def values(mask):
        first = (mask >> 10) & ((1 << 70) - 1)
        second = mask >> 80
        dd = mult * second.bit_count()
        by2 = 9 * mult * first.bit_count()
        ddw = factor * sum(f((i // 10) % 10) * q(i % 10) for i in bits(second))
        by2w = factor * 272 * sum(q(i % 10) for i in bits(first))
        return dd, ddw, dd + by2, ddw + by2w

    best = defaultdict(dict)
    for k in range(1, len(frontier) + 1):
        done = False
        for group in combinations(frontier, k):
            m = union(whole[i] for i in group)
            makesD = m & 1023 == u
            for obj, v in enumerate(values(m)):
                for keep in range(1 + int(makesD)):
                    slot = best[obj, keep]
                    if k not in slot or v > slot[k][0]:
                        slot[k] = (v, [group])
                    elif v == slot[k][0]:
                        slot[k][1].append(group)
            if m == union(whole):
                done = True
        if done:
            break
    return best


def local(slot):
    # Stop at the first maximum. Is there a chain of optimizers?
    start = min(slot)
    end = min(k for k in slot if slot[k][0] == slot[max(slot)][0])
    seq = []
    chain = []
    for k in range(start, end + 1):
        score, groups = slot[k]
        chain = [
            set(g) for g in groups if k == start or any(r.issubset(g) for r in chain)
        ]
        seq.append([score, list(groups[0])])
    return start, seq, bool(chain)


def curve(group, tasks):
    low = sum(x[0] for x in tasks)
    dp = [0]
    increments = []
    bad = Counter()
    example = {}
    two = 0
    for j, (start, seq, chain) in enumerate(tasks):
        scores = [s for s, g in seq]
        two += scores[min(2 - start, len(scores) - 1)]
        inc = [s - r for r, s in zip(scores, scores[1:])]
        increments.extend(inc)
        for name, flag in (
            ("nonconcave", inc != sorted(inc, reverse=True)),
            ("reselect", not chain),
        ):
            if flag:
                bad[name] += 1
                example.setdefault(name, [j, seq])
        if len(scores) == 1:
            dp = [s + scores[0] for s in dp]
        else:
            next_dp = [-1] * (len(dp) + len(inc))
            for k, v in enumerate(scores):
                for r, old in enumerate(dp):
                    next_dp[k + r] = max(next_dp[k + r], old + v)
            dp = next_dp
    high = low + len(dp) - 1
    assert dp[0] == sum(seq[0][0] for _, seq, _ in tasks)
    assert dp[-1] == sum(seq[-1][0] for _, seq, _ in tasks)
    assert all(v <= w for v, w in zip(dp, dp[1:]))
    if not bad["nonconcave"]:
        assert sorted(increments, reverse=True) == [b - a for a, b in zip(dp, dp[1:])]
    print(
        group,
        "range",
        low,
        high,
        "stats",
        sorted(bad.items()),
        "at cap 2",
        two,
        "to match",
        low + next(k for k, v in enumerate(dp) if v >= two),
    )
    print(
        "values",
        [
            (i, dp[min(i - low, len(dp) - 1)])
            for i in sorted({low, 7574, 7800, 7930, 7968, high})
            if low <= i <= high
        ],
    )
    print("examples", example)
    return [low, dp]


def main():
    tasks = defaultdict(list)
    for j, a, z, ps, B in read():
        best = menus(matrix(z["q"], ps, B), ps, a)
        assert len(best) == 8
        for key, slot in best.items():
            tasks[key].append(local(slot))
    with open("target/frontier", "w") as f0, open("target/local", "w") as f1:
        for group in sorted(tasks):
            result = curve(group, tasks[group])
            print(json.dumps([group, result], separators=(",", ":")), file=f0)
            for j, record in enumerate(tasks[group]):
                print(json.dumps([group, j, record], separators=(",", ":")), file=f1)


if __name__ == "__main__":
    main()

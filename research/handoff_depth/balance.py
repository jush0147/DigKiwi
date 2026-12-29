"""Integer certificates for concavity of the optimal DD budget curve."""

from collections import Counter
from itertools import combinations
from cover import read, matrix, union, bits
from score import f, q


def maximal(ms):
    ordered = sorted(set(ms), key=lambda x: (-x.bit_count(), x))
    answer = []
    for z in ordered:
        if not any(z | m == m for m in answer):
            answer.append(z)
    return answer


def layers(ms):
    full = union(ms)
    out = []
    top = maximal(ms)
    last = [0]
    while last != [full]:
        last = maximal([z | m for z in last for m in top])
        out.append(last)
    return out


def two_menus(A, C, mid):
    both = A & C
    some = A | C
    left = [(i, z) for i, z in enumerate(mid) if z & both == both]
    return next(((i, j) for i, c in left for j, d in left if some & ~c & ~d == 0), None)


def weight(x):
    return sum(f(i // 10 % 10) * q(i % 10) for i in bits(x))


def margin(A, B, C, w):
    return 41 * (w(B & ~A) + w(B & ~C)) - 43 * (w(A & ~B) + w(C & ~B))


def check():
    stats = Counter()
    with open("target/comparisons", "w") as log:
        for j, a, z, ps, boards in read():
            masks = matrix(z["q"], ps, boards)["DD"]
            front = layers(masks)
            if not front:
                assert not union(masks)
                continue
            stats["positive"] += 1
            for k in range(2, len(front)):
                mid = front[k - 1]
                for il, A in enumerate(front[k - 2]):
                    for ir, C in enumerate(front[k]):
                        pair = two_menus(A, C, mid)
                        if pair is not None:
                            stats["paired"] += 1
                            print(j, k, il, ir, *pair, file=log)
                            continue
                        # It suffices to use a single middle menu twice.
                        margins = [
                            (margin(A, B, C, int.bit_count), margin(A, B, C, weight))
                            for B in mid
                        ]
                        i = max(range(len(mid)), key=lambda i: min(margins[i]))
                        assert min(margins[i]) >= 0
                        stats["single"] += 1
                        print(j, k, il, ir, i, i, *margins[i], file=log)
                        if not min(margins[i]):
                            print("binding", j, a["tag"], k, il, ir, i, margins[i])
                            stats["binding"] += 1
                            sharp(masks, A, mid[i], C)
    print("certificate", sorted(stats.items()))
    assert stats["binding"] == 1


def sharp(ms, A, B, C):
    assert A == ms[0] and B == ms[3] | ms[4] and C == ms[2] | ms[3] | ms[4] == union(ms)
    H = C & ~B
    high = {100 * p + xy for p in range(7) for xy in [16, 26, 61, 62]}
    assert set(bits(H)) == high - {126}
    assert (A & B & C) >> 126 & 1
    H = H | (1 << 126)
    assert all(f(i // 10 % 10) * q(i % 10) == 68 for i in bits(C))
    print("high requests", list(bits(H)))
    for k, S in enumerate([A, B, C], 1):
        profiles = sorted(
            {
                (z.bit_count(), (z & H).bit_count())
                for g in combinations(ms, k)
                for z in [union(g)]
            },
            reverse=True,
        )
        print(k, S.bit_count(), (S & H).bit_count(), profiles)
        # On [43/41,10/9], affine comparisons need only the two endpoints.
        for num, den in [(43, 41), (10, 9)]:
            v = den * S.bit_count() + (num - den) * (S & H).bit_count()
            assert v == max(den * n + (num - den) * h for n, h in profiles)
    assert A.bit_count() + C.bit_count() - 2 * B.bit_count() == -2
    assert (A & H).bit_count() + H.bit_count() - 2 * (B & H).bit_count() == 41


if __name__ == "__main__":
    check()

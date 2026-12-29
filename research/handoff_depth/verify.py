"""Recompute local optima via all attainable unions, without a dominance filter."""

from fractions import Fraction
import json
from cover import read, matrix, union, bits
from score import f, q


def attainable(ms):
    dist = {}
    for m in ms:
        new = {}
        for z, d in dist.items():
            new[z | m] = min(new.get(z | m, 100), d + 1)
        new[m] = 1
        for z, d in new.items():
            dist[z] = min(dist.get(z, 100), d)
    return dist


def main():
    with open("target/local") as f0:
        local = {(tuple(key), j): rec for key, j, rec in map(json.loads, f0)}
    with open("target/covers") as f0:
        certs = list(map(json.loads, f0))
    # Independent check of the rounded chain normalizations.
    for i in range(10):
        assert sum(q(x) for x in range(10) if x != i) == 18 - q(i)
        assert f(i) == 272 * Fraction(q(i), 18 - q(i))
        assert sum(
            f(x) * q(y) for x in range(10) if x != i for y in range(10) if y != x
        ) == 272 * (18 - q(i))
    total = 0
    max_states = 0
    for j, a, z, ps, boards in read():
        masks = matrix(z["q"], ps, boards)
        for name, ms in masks.items():
            dist = attainable(ms)
            full = union(ms)
            solution, packing = certs[j][name]
            assert union(ms[i] for i in solution) == full
            assert dist[full] == len(solution) and all((full >> p) & 1 for p in packing)
            total += 1
            max_states = max(max_states, len(dist))
            if name != "pace":
                continue
            params = [int(v) for v in a["garbage"][4:7]]
            mult = 7 // len(ps)
            w = mult
            for x in params:
                w *= f(x)

            def score(t):
                by2 = t >> 10 & ((1 << 70) - 1)
                dd = t >> 80
                n = v = 0
                for i in bits(by2):
                    x = i % 10
                    for y in range(10):
                        if y != x:
                            n += mult
                            v += w * f(x) * q(y)
                d = mult * dd.bit_count()
                dw = sum(w * f(i // 10 % 10) * q(i % 10) for i in bits(dd))
                return d, dw, d + n, dw + v

            values = {m: score(m) for m in dist}
            for keep in (0, 1):
                allowed = {
                    m: k for m, k in dist.items() if not keep or m & 1023 == full & 1023
                }
                for obj in range(4):
                    start, seq, _ = local[(obj, keep), j]
                    assert start == min(allowed.values())
                    assert seq[-1][0] == values[full][obj]
                    assert len(seq) == 1 or seq[-2][0] < seq[-1][0]
                    for k, (value, group) in enumerate(seq, start):
                        assert len(set(group)) == k
                        m = union(ms[i] for i in group)
                        assert m in allowed and values[m][obj] == value
                        assert (
                            max(values[r][obj] for r in allowed if allowed[r] <= k)
                            == value
                        )
    print("cover minima", total, "peak unions", max_states, "budget lists", len(local))


if __name__ == "__main__":
    main()

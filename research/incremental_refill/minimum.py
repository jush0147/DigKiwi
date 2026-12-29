"""Minimum certificate size in the exit-query model."""

import itertools
import json
from collections import Counter

from factors import Z, compile_all, priced
from model import ELEVEN, bits, data, details, join, score, short, small
from online import idx


def count(files):
    for f in files:
        v = Counter()
        for row in open("target/" + f + "-log"):
            v.update(json.loads(row))
        print(f, sorted(v.items()))


def main():
    old, y, times = data()
    a = compile_all(old, y)
    full = Z(short)
    goal = priced(a, full)
    assert goal == priced(a, full, False)
    val, c = score(y, record=True)
    assert goal == val and all(m.bit_count() == 1 for m in c)
    support = join(c)
    print("winning exits", list(bits(support)))
    lower = 0
    cnt = 1
    live = Z([int(s.split()[7]) for s in open("target/on") if s[0].isdigit()])
    assert priced(a, live, False) == priced(a, live) == goal
    assert live & support == support
    print("upper bounds using published tables")
    for name, q in [("11", ELEVEN), *[(str(i), m) for i, m in enumerate(small)]]:
        print(name, priced(a, Z(q), False), priced(a, Z(q)))
    evidence = []
    for f in a:
        forced = f.cost(goal)
        assert (forced & live) == forced
        left = f.mask & ~forced
        print(
            "first",
            f.id,
            "old",
            f.val(0),
            "new",
            f.val(full),
            "singletons",
            list(bits(forced)),
            "remaining upper",
            f.val(forced),
        )
        for e in bits(forced):
            evidence.append([f.id, "all_except", e, f.val(full ^ (1 << e))])
        assert forced & support == f.mask & support
        for d in range(3):
            opts = []
            for add in itertools.combinations(bits(left), d):
                m = forced | Z(add)
                v = f.val(m)
                opts.append((v, m))
                evidence.append([f.id, "forced_plus", add, v])
            valid = [m for v, m in opts if v <= goal]
            print(
                "  additional",
                d,
                "tested",
                len(opts),
                "best upper",
                min(opts)[0],
                "workable",
                len(valid),
            )
            if valid:
                cnt *= len(valid)
                lower += forced.bit_count() + d
                assert live & f.mask in valid
                print(
                    "  least S paths at min", min(sum(len(idx[e]) for e in bits(m)) for m in valid)
                )
                break
        else:
            raise AssertionError()
    assert lower == live.bit_count()
    print("fewest", lower, "ways", cnt)
    with open("target/probes", "w") as out:
        for q in evidence:
            print(json.dumps(q, separators=(",", ":")), file=out)
    # Cross-check both extremal inputs on the actual queried set without tensor reductions.
    lo = [v if live >> details[i][0] & 1 else 0 for i, v in enumerate(y)]
    hi = [v if live >> details[i][0] & 1 else old[i] for i, v in enumerate(y)]
    assert score(lo)[0] == goal == score(hi)[0]
    print("direct tree matches")
    count(("warm", "cold", "online", "audit"))


if __name__ == "__main__":
    main()

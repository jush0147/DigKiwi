"""How much of the rival first move can be paid without paying any [625] route?"""

import numpy as np
import sys
from tree import Tree, inputs, maximize
from fractions import Fraction


def roots(data, t):
    return np.array(
        [
            {s: i for i, s in enumerate(t.steps)}.get(
                (p[0][0], p[0][1], tuple(p[0][2]), p[0][3], p[0][4]), -1
            )
            for e, s, p, v in data
        ],
        np.int32,
    )


def profiles(b, st):
    # Features here are functions of the terminal position only.
    yield "state", np.arange(len(st), dtype=np.int32)
    yield "board", st[:, 0]
    for k in (4, 3, 2, 1):
        vals = np.zeros(len(b), np.int64)
        for i in range(k):
            vals += b[:, i].astype(np.int64) << (10 * i)
        yield f"low{k}", np.unique(vals, return_inverse=True)[1][st[:, 0]]


def extract(first, primary, b, st, links, j, rev):
    link = links[:, 3]
    who = first[links[:, 0]]

    def streams():
        for name, ids in profiles(b, st):
            yield name, ids[link]
        for tag, vs in [("tag", link), ("tag_board", st[link, 0])]:
            from tree import unique

            yield tag, unique(vs.astype(np.int64) * 24000 + links[:, 1])[1]

    with open("target/profiles", "w") as file:
        for name, src in streams():
            seen = np.zeros(src.max() + 1, bool)
            seen[src[who == primary]] = True
            private = maximize((~seen[src]).astype(np.int64), rev, len(j))
            np.packbits(private.astype(np.uint8)).tofile("target/" + name + ".bits")
            print(name, len(seen), int(seen.sum()), int(private.sum()), file=file)
            if name == "low3":
                vals = b[:, :3].astype(np.int64) @ np.array([1, 1024, 1048576])
                premium = np.unique(vals)[~seen]
                assert np.array_equal(
                    np.isin(vals, premium, kind="sort")[st[link, 0]], ~seen[src]
                )
                premium.astype("<u4").tofile("target/premium")
                np.save("target/priced.npy", ~seen[src])


def trial():
    cached = "cached" in sys.argv
    if cached:
        from tree import pieces

        data = pieces()
        j, i = [np.load("target/" + n + ".npy") for n in ("j", "i")]
    else:
        data, b, st, links, j, i, rev = inputs()

    t = Tree(data, j, i)
    first = roots(data, t)
    assert (first[j] >= 0).all()
    primary = t.steps.index(("L", True, (625,), 3, "S"))
    goals = (np.ones_like(i), t.w)
    base = [t.evaluate(v) for v in goals]
    assert [int(p[primary]) for p in base] == [7256, 12551860]
    print("primary", primary, "steps", t.steps)
    for score in base:
        print("scores", score.tolist())
    if not cached:
        extract(first, primary, b, st, links, j, rev)
    with open("target/profiles") as file:
        sets = iter(file.readlines())
    for line in sets:
        name, total, common, expected = line.split()
        private = np.unpackbits(
            np.fromfile("target/" + name + ".bits", np.uint8), count=len(j)
        ).astype(np.int64)
        assert private.sum() == int(expected) and not private[first[j] == primary].any()
        print(line.strip())
        for x, v in enumerate(goals):
            p = base[x][primary]

            # For a fixed premium set the best rival gives an upper envelope
            # in K. Dinkelbach steps stop at an exact crossing.
            def test(K):
                w = K.denominator + private * (K.numerator - K.denominator)
                assert int(v.sum()) * int(K.numerator) < 2**63
                z = t.evaluate(v * w, True)
                assert z[primary] == p * K.denominator
                z[primary] = -1
                k = int(np.argmax(z))
                return k, int(z[k])

            score = t.evaluate(v * private, True)
            k = int(np.argmax(score))
            if score[k] == 0:
                print("none")
                continue
            a = t.selected(k)
            while True:
                A = int(v[a].sum())
                B = int((v[a] * private[a]).sum())
                r = Fraction(int(p) - A + B, B)
                k, top = test(r)
                a = t.selected(k)
                if top == int(p) * r.denominator:
                    break
                assert top > int(p) * r.denominator
            print(
                x,
                "ratio",
                str(r),
                float(r),
                "best",
                k,
                int(v[a].sum()),
                int((v[a] * private[a]).sum()),
                "at 2",
                test(Fraction(2)),
                "private",
                score.tolist(),
                flush=True,
            )

            if name == "low3":
                ax = t.selected(4)
                np.save("target/low3-" + str(x) + ".npy", ax)
                print(
                    "same policy at both endpoints",
                    [
                        (int(m[ax].sum()), int((m[ax] * private[ax]).sum()))
                        for m in goals
                    ],
                )
                print("scores at two", t.evaluate(v * (1 + private)).tolist())


if __name__ == "__main__":
    trial()

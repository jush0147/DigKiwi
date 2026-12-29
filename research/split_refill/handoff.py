"""Tie-breaking after #343. Run in research/split_refill."""

import sys
import json
import lzma
import subprocess
from collections import Counter

sys.path.insert(0, "../multi_return")
from replay import run


def cases():
    with lzma.open("../incremental_refill/evidence/keys.xz") as f:
        return [a for a in map(json.loads, f) if a["tag"].startswith("best.")]


def request(a, t):
    n = len(a["keys"])
    assert len(t) == n + 1 and n in (8, 9) and t[-1][0] == 7
    assert t[-3][0] >= 5 and t[-3][0] + t[-3][1] >= 8
    assert t[-2][0] == 6

    def step(s):
        d, g, b, h, c = s[:5]
        return b, g, h, c, int(a["garbage"][min(d, 6)])

    return list(map(step, t[-3:]))


def generate():
    raw = cases()
    path = run(raw)
    with open("target/handoff-in", "w") as f:
        for a in raw:
            print(json.dumps(request(a, path[a["tag"]]), separators=(",", ":")), file=f)
    with open("target/handoff-in") as f, open("target/handoff", "w") as out:
        subprocess.run(["target/release/handoff"], stdin=f, stdout=out, check=True)


def change(a, x, ks):
    holes = a["garbage"][:7] + str(x)
    while len(holes) < 100:
        holes += str((int(holes[-1]) + 1) % 10)
    return dict(
        a,
        tag=a["tag"] + "." + str(x),
        garbage=holes,
        keys=a["keys"][: len(a["keys"]) + 1 - len(ks)] + ks,
    )


def test():
    raw = cases()
    answers = list(map(json.loads, open("target/handoff")))
    assert len(raw) == len(answers) == 7256 and len(
        set((z["pieces"][:9], z["garbage"][:7]) for z in raw)
    ) == len(raw)
    stats = Counter()
    weighted = Counter()
    hist = Counter()
    needed = Counter()
    antichain = Counter()
    examples = {}
    catalogs = []
    todo = []
    for j, (a, (old, one, two, single, m, keys, catalog)) in enumerate(
        zip(raw, answers, strict=True)
    ):
        assert old & ~one == one & ~two == two & (1 << int(a["garbage"][6])) == 0
        assert two == sum(1 << x for x, _ in keys)
        assert max(old.bit_count(), one.bit_count()) <= two.bit_count()
        assert old.bit_count() <= single <= two.bit_count()
        s, t, q = map(int, a["garbage"][4:7])

        def factor(i):
            return 16 if i in (0, 9) else 34

        weight = factor(s) * factor(t) * factor(q)
        for name, mask in [
            ("total", 1023 ^ (1 << q)),
            ("old", old),
            ("one", one),
            ("two", two),
        ]:
            weighted[name] += weight * (2 * mask.bit_count() - (mask & 513).bit_count())
        assert m == len(catalog)
        masks = {mask for mask, _ in catalog}
        assert old in masks and max(map(int.bit_count, masks)) == single
        assert all(mask & ~two == 0 for mask in masks)
        weighted["single"] += weight * max(
            2 * x.bit_count() - (x & 513).bit_count() for x in masks
        )
        maximal = sorted(
            x for x in masks if not any(x != y and x | y == y for y in masks)
        )
        antichain[len(maximal)] += 1
        assert any(x | y == two for x in maximal for y in maximal)
        free = 1 if two in masks else 2
        extra = 0 if two == old else 1 if any(old | x == two for x in maximal) else 2
        needed[free, extra] += 1
        examples.setdefault((free, extra), (a["tag"], old, maximal))
        for b, (_, moves) in enumerate(catalog):
            assert len(moves) == 2
            catalogs.append(
                (j, dict(a, tag=f"{a['tag']}.board.{b}", keys=a["keys"][:-2] + moves))
            )
        hist[old.bit_count(), one.bit_count(), two.bit_count(), single] += 1
        stats.update(
            dict(
                old=old.bit_count(),
                one=one.bit_count(),
                two=two.bit_count(),
                single=single,
                changed_first=old != one,
                changed_two=old != two,
                flexible=two.bit_count() > single,
                boards=m,
            )
        )
        for x, cmd in keys:
            assert len(cmd) == (1 if old >> x & 1 else 2 if one >> x & 1 else 3)
            todo.append((j, change(a, x, cmd)))
    print("conditional", len(raw) * 9, sorted(stats.items()))
    print("rounded numerator", sorted(weighted.items()))
    print("min boards (min 1), extra if keeping old", sorted(needed.items()))
    print("maximal masks", sorted(antichain.items()))
    for k in sorted(examples):
        print(k, examples[k])
    print("old one two single count")
    for h, n in sorted(hist.items()):
        print(*h, n)
    return raw, todo, catalogs


def check():
    raw, todo, catalogs = test()
    baseline = run(raw)
    ledger = {}
    locks = 0
    for k in range(0, len(todo), 256):
        batch = todo[k : k + 256]
        paths = run([a for j, a in batch])
        for j, a in batch:
            old = baseline[raw[j]["tag"]]
            t = paths[a["tag"]]
            assert len(t) == len(old) + 1 and t[-1][0] == 8
            assert all(s[:2] == v[:2] for s, v in zip(old, t[:-1], strict=True))
            assert t[-2][3:6] == old[-1][3:]
            assert max(map(len, a["keys"])) <= 40
            for i, key in enumerate(a["keys"]):
                d, g = t[i][:2]
                # Ignore all observations beyond the relevant tape.
                obs = (
                    tuple(a["keys"][:i]),
                    a["pieces"][: min(i + 6, 10)],
                    a["garbage"][: min(8, d + g)],
                )
                assert ledger.setdefault(obs, key) == key
            locks += len(a["keys"])
    seen = set()
    for k in range(0, len(catalogs), 256):
        batch = catalogs[k : k + 256]
        paths = run([a for j, a in batch])
        for j, a in batch:
            old = baseline[raw[j]["tag"]]
            t = paths[a["tag"]]
            assert all(u[:2] == v[:2] for u, v in zip(t, old, strict=True))
            assert t[-1][3:] == old[-1][3:]
            assert max(map(len, a["keys"])) <= 40
            seen.add((j, tuple(t[-1][2])))
    assert len(seen) == len(catalogs)
    print("distinct catalog boards replayed", len(seen), end=" ")
    print("next", len(todo), "locks", locks, "decisions", len(ledger))


if __name__ == "__main__":
    {"generate": generate, "check": check, "saved": test}[sys.argv[1]]()

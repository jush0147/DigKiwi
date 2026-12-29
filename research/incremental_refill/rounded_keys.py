"""Independent construction of commands for the five-exit rounded Q optimizer."""

import json
import subprocess
from collections import Counter

from rounded import short, choose, mass, data, tree, details, worlds, bits, join
from replay_cases import setup, run


def recover(z, check_full=False):
    root = tree("legal")
    four = {418, 428, 443, 444}
    five = four | {419}

    def opt(keep):
        root.reset(z, keep)
        return choose(root, lambda m: (mass(m), m.bit_count()))[0]

    unrestricted = opt(short)
    prev = opt(four)
    p = opt(five)
    if check_full:
        assert p == unrestricted
    for word, m in (("gain", p & ~prev), ("loss", prev & ~p)):
        print(
            word,
            m.bit_count(),
            mass(m),
            sorted(
                Counter((worlds[i][0][:2], *worlds[i][1:3]) for i in bits(m)).items()
            ),
        )
    # Synthesize one policy hitting exactly the target, by setting unit
    # rewards on that support and forbidding routes outside the five exits.
    policy = {}
    val, _ = root.score(p, policy=policy)
    assert val == p.bit_count()
    root.leaves(z, five)
    selected = list(root.replay(p, policy))
    assert join(s for j, s in selected) == p
    print("success", val, mass(p))
    return [(i, j) for j, s in selected for i in bits(s)]


def main():
    old, y, times = data()
    recover(old)
    rows = recover(y, check_full=True)
    actions = {}
    exits = Counter()
    nlocks = 0
    with open("target/rounded-keys", "w") as out:
        for k in range(0, len(rows), 256):
            group = rows[k : k + 256]
            batch = [setup("rounded", i, j, times) for i, j in group]
            script = "".join(json.dumps(z) + "\n" for _, z, _ in batch)
            tails = subprocess.run(
                ["target/release/restore"],
                input=script,
                text=True,
                capture_output=True,
                check=True,
            )
            for (item, _, _), tail in zip(
                batch, tails.stdout.splitlines(), strict=True
            ):
                item["keys"].extend(json.loads(tail))
                assert max(map(len, item["keys"])) <= 40
            traces = run([item for item, _, _ in batch])
            for (_, j), (item, _, turn) in zip(group, batch, strict=True):
                trace = traces[item["tag"]]
                e, m, path, *_ = details[j]
                assert len(trace) <= 10 and trace[-1][0] == 7 and trace[turn][0] == 6
                assert (
                    trace[turn - 1][0] == 5
                    and trace[len(path)][0] == 5
                    and len(path) <= 6
                )
                for n, (piece, d, b, g, h) in enumerate(path):
                    assert trace[n][6] == piece and trace[n][8] == d
                    assert trace[n + 1][1:4] == [g, list(b) + [0] * (15 - len(b)), h]
                for n, key in enumerate(item["keys"]):
                    a = trace[n]
                    obs = (
                        tuple(item["keys"][:n]),
                        item["pieces"][: min(9, n + 6)],
                        item["garbage"][: min(7, a[0] + a[1])],
                    )
                    assert actions.setdefault(obs, key) == key
                nlocks += len(item["keys"])
                exits[e] += 1
                print(json.dumps(item, separators=(",", ":")), file=out)
    print("verified", len(rows), nlocks, len(actions), sorted(exits.items()))


if __name__ == "__main__":
    main()

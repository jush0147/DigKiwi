"""Replay the two fixed lower strategies, using the #340 reconstruction checks."""

import json
import subprocess
from collections import Counter
from verify import first, realize, times, details
from replay_cases import setup, run


def replay(name):
    rows, _ = realize(name, False)
    actions = {}
    exits = Counter()
    nlocks = 0
    with open("target/" + name + "-keys", "w") as out:
        for k in range(0, len(rows), 256):
            group = rows[k : k + 256]
            batch = [setup(name, i, j, times) for i, j in group]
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
                assert path[0] == first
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
    for name in ["stagefirst11", "stagefirst22"]:
        replay(name)

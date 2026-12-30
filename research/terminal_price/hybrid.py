"""Use the literal #338 keys up to the first refill and #350 on the other cases."""

import itertools
import json
import lzma
from collections import Counter
from recheck import item, run
from tree import WORDS, pieces
from overlap import first


def originals():
    with (
        lzma.open("../incremental_refill/evidence/keys.xz") as f,
        lzma.open("../split_refill/evidence/handoff.xz") as g,
    ):
        for game in map(json.loads, f):
            kind, w, stq, e, j = game["tag"].split(".")
            if kind == "best":
                result = json.loads(next(g))
                yield (
                    1000 * WORDS.index(w) + int(stq),
                    (int(j), game["keys"], dict(result[5])),
                )
        assert not next(g, None)


def audit():
    old = dict(originals())
    data = pieces()
    seen = set()
    ledger = {}
    count = Counter()
    lengths = []
    with open("target/routes") as f:
        windows = (r for r in map(json.loads, f) if r[0] == "window")
        while batch := list(itertools.islice(windows, 512)):
            games = []
            metadata = []
            for r in batch:
                _, _, _, i, x, _, _, _, _, _, z, keys = r
                j, old_keys, extensions = old[i]
                k, trigger = first(data[j][2])
                if trigger:
                    buttons = old_keys[:k] + keys[k:]
                else:
                    z = int(x in extensions)
                    buttons = old_keys
                    if z:
                        suffix = extensions[x]
                        buttons = old_keys[: len(old_keys) + 1 - len(suffix)] + suffix
                assert (i, x) not in seen and z >= int(x in extensions)
                assert buttons[:k] == old_keys[:k]
                seen.add((i, x))
                games.append(dict(item(r), keys=buttons))
                metadata.append((trigger, k, z, int(x in extensions)))
            traces = run(games)
            for game, (trigger, k, z, baseline) in zip(games, metadata, strict=True):
                path = traces[game["tag"]]
                buttons = game["keys"]
                n = len(buttons) - z
                assert 7 <= n <= 9 and path[n - 1][0] == 6 and path[n][0] == 7
                assert path[min(n, 8)][0] >= 6 and path[6][0] >= 5
                assert path[-1][0] == 7 + z
                detected = next(
                    (
                        lock + 1
                        for lock, step in enumerate(path[:6])
                        if step[0] < 5 and not step[7]
                    ),
                    None,
                )
                assert detected == (k if trigger else None)
                if trigger:
                    assert path[k][1] == 9 and k >= 3
                for lock, key in enumerate(buttons):
                    obs = (
                        tuple(buttons[:lock]),
                        game["pieces"][: min(lock + 6, 9)],
                        game["garbage"][: min(8, sum(path[lock][:2]))],
                    )
                    assert ledger.setdefault(obs, key) == key
                    lengths.append(len(key))
                count.update(
                    dict(
                        A=1, B=z, old=baseline, reset=int(trigger), gained=z - baseline
                    )
                )
    assert (len(seen), count["B"], count["old"]) == (65304, 26344, 13007)
    assert max(lengths) <= 40
    print(
        dict(count),
        "locks",
        len(lengths),
        "max",
        max(lengths),
        "decisions",
        len(ledger),
    )


if __name__ == "__main__":
    audit()

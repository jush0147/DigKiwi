"""Verify every successful world of one optimal policy, plus the two timing pairs."""

import json
import subprocess
import sys
from collections import Counter, defaultdict

from info import before
from model import U, bits, data, details, policy, score, worlds

sys.path.insert(0, "../third_handoff")
from commands import advance, run


def selection(y):
    out = []
    for j, m in policy(y):
        for i in bits(m):
            out.append(("best", i, j))
    assert len(out) == 7256
    for w, s, t, q, r, mode, keep in [
        ("JSO", 3, 2, 3, 7, "legal", {443, 444}),
        ("JOS", 1, 2, 1, 8, "exit", {428}),
    ]:
        indices = [worlds.index((w, s, t, a)) for a in (q, r)]
        ask = sum(1 << i for i in indices)
        assert score(y, mode, q=ask)[0] == 2
        assert score(y, "lateQ" if mode == "legal" else "legal", q=ask)[0] == 1
        by_prefix = defaultdict(dict)
        for j, (e, _, path, *_) in enumerate(details):
            if e in keep:
                for i in indices:
                    if y[j] >> i & 1:
                        by_prefix[before(path, mode)].setdefault(i, j)
        chosen = next(v for v in by_prefix.values() if len(v) == 2)
        for i in indices:
            out.append(("delay" if mode == "legal" else "oracle" + str(i), i, chosen[i]))
    return out


def setup(tag, i, j, times):
    e, m, path, *_ = details[j]
    w, s, t, q = worlds[i]
    assert m >> s & 1
    seq = "SJILTI" + w
    holes = "4872" + str(s) + str(t) + str(q)
    state = "L", 3, (513,), 0, holes
    keys = []
    for piece, d, v, g, h in path:
        k, state = advance(seq, state, piece, d, v)
        assert state[:2] == (h, g)
        keys.append(k)
    turn = next(6 + k for k, z in enumerate(times) if z[j] >> i & 1)
    ask = [v, g, h, seq[len(keys) :], t, q, turn - len(keys)]
    seq += "".join(c for c in U if c not in w) + "IJLOSTZ" * 2
    while len(holes) < 100:
        holes += str((int(holes[-1]) + 1) % 10)
    item = dict(
        tag=f"{tag}.{w}.{s}{t}{q}.{e}.{j}",
        keys=keys,
        pieces=seq,
        garbage=holes,
        start=[[513] + [0] * 8, 3, 0, "L"],
    )
    return item, ask, turn


def main():
    _, y, times = data()
    rows = selection(y)
    ledger = {}
    exits = Counter()
    turns = Counter()
    locks = 0
    with open("target/keys", "w") as out:
        for k in range(0, len(rows), 256):
            batch = rows[k : k + 256]
            raw = [setup(*a, times) for a in batch]
            script = "".join(json.dumps(z) + "\n" for _, z, _ in raw)
            tails = subprocess.run(
                ["target/release/restore"],
                input=script,
                text=True,
                stdout=subprocess.PIPE,
                check=True,
            )
            for (item, _, _), suffix in zip(raw, tails.stdout.splitlines(), strict=True):
                item["keys"].extend(json.loads(suffix))
                assert max(map(len, item["keys"])) <= 40
            traces = run([item for item, _, _ in raw])
            for (tag, i, j), (item, _, turn) in zip(batch, raw, strict=True):
                e, _, path, *_ = details[j]
                trace = traces[item["tag"]]
                assert (
                    len(trace) <= 10
                    and trace[-1][0] == 7
                    and trace[turn][0] == 6
                    and trace[turn - 1][0] == 5
                )
                assert len(path) <= 6 and trace[len(path)][0] == 5
                for n, (piece, d, b, g, h) in enumerate(path):
                    assert trace[n][6] == piece and trace[n][8] == d
                    assert trace[n + 1][1:4] == [g, list(b) + [0] * (15 - len(b)), h]
                for n, key in enumerate(item["keys"]):
                    # Only displayed letters and holes, capped at those that score.
                    a = trace[n]
                    obs = (
                        tag,
                        tuple(item["keys"][:n]),
                        item["pieces"][: min(9, n + 6)],
                        item["garbage"][: min(7, a[0] + a[1])],
                    )
                    assert ledger.setdefault(obs, key) == key
                if tag != "best":
                    print(item["tag"], item["keys"], [a[1] for a in trace])
                else:
                    exits[e] += 1
                    turns[len(item["keys"])] += 1
                print(json.dumps(item, separators=(",", ":")), file=out)
                locks += len(item["keys"])
    print("native", len(rows), "locks", locks, "decisions", len(ledger))
    print("policy exits", sorted(exits.items()), "lengths", sorted(turns.items()))


if __name__ == "__main__":
    main()

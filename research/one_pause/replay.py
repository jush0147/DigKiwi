"""Replay branching witnesses from lock 0 with the project's native engine."""
import gzip
import json
import subprocess

from observations import SHA, view

keys = dict(SD="v", Left="l", Right="r", Hold="H", Rot180="2", HD="!", CW=">", CCW="<")
cases = []
checks = []


def add(tag, pieces, garbage, script, check):
    while len(garbage) < 100:
        garbage.append((garbage[-1] + 1) % 10)
    for i in range(0, len(pieces), 7):
        bag = pieces[i:i+7]
        assert len(set(bag)) == len(bag)
    assert all(x != y for x, y in zip(garbage, garbage[1:]))
    cases.append(dict(tag=tag, pieces=pieces, garbage="".join(map(str, garbage)), keys=script))
    checks.append(check)


def norm(row):
    b = row[2].copy()
    while b and not b[-1]:
        b.pop()
    return [row[0], row[1], b, row[3], row[4], row[5]]


# Adjacent bags. Leave O in Hold and start the second bag with O.
add("empty", "OJLZSTIOTLJSIZ", [2,3,8,1,2,3,7,8,9],
    ["Hlll2!", "2!", "rrrr>!", "rrr!", "lll2!", "!"],
    [(6, [4, 5, [], "O", "O", list("TLJSI")])])

paths = {(a, k): routes for a, k, routes in map(json.loads, open("target/paths"))}
for game, k in [(14,86), (52,18), (61,67)]:
    raw = subprocess.check_output(["git", "show", f"{SHA}:research/visible_cost/blind/{game:02d}.jsonl.gz"])
    history = list(map(json.loads, gzip.decompress(raw).splitlines()))
    script = []
    check = []
    holes = []
    pieces = ""
    for t, entry in enumerate(history[:k+1]):
        o = entry["observation"]
        b, w, h = view(o)
        d, g = 100 - o["remaining"], len(h)
        assert holes[d:] == h[:len(holes)-d]
        holes = holes[:d] + h
        j = t + int(o["hold"] is not None)
        assert pieces[j:] == w[1:1+len(pieces)-j]
        pieces = pieces[:j] + w[1:]
        check.append((t, [d, g, b, o["hold"], o["current"], o["next"]]))
        if t == k:
            add(f"actual-{game}-{k}", pieces, holes.copy(), script, check)
            break
        if t == k-1 and game != 14:
            for n, (hs, moves) in enumerate(paths[game,k]):
                assert list(map(int, hs[:g])) == h
                # Only the six pieces in the pre-refill view can be played.
                # For replay, fill the preview beyond them with valid bag completions.
                more = pieces + "".join(sorted(set("IJLOSTZ") - set(pieces[len(pieces)//7*7:]))) + "IJLOSTZ"
                trace = check.copy()
                for a, (_, saved, rows, key) in enumerate(moves):
                    u = j+a+1
                    trace.append((k+a, [d+a, 9-a, rows, saved, more[u], list(more[u+1:u+6])]))
                add(f"branch-{game}-{k}-{n}-{hs}", more, holes[:d] + list(map(int, hs)),
                    script + [v[3] for v in moves], trace)
        script.append("".join(keys[s] for s in entry["decision"]["inputs"]))

payload = "".join(json.dumps(x, separators=(",", ":"))+"\n" for x in cases)
open("target/replays", "w").write(payload)
res = subprocess.check_output(["target/release/verify"], input=payload.encode())
open("target/native", "wb").write(res)
assert len(res.splitlines()) == len(cases)
for case, checks1, line in zip(cases, checks, res.splitlines()):
    tag, trace, final = json.loads(line)
    assert tag == case["tag"]
    states = trace + [final]
    for t, target in checks1:
        assert norm(states[t]) == target, (tag, t, norm(states[t]), target)
print(len(cases), "replays", sum(len(x["keys"]) for x in cases), "locks")

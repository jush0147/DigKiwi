"""Post-draw checks for one-sided stopping. Never used to choose a move."""
from collections import Counter
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from archive import ARMS, N, check, name, motion, rewrite, independent
from calibrate import events
from gate import low, impossible, successors, sift, ROW
import subprocess


def cap(o):
    return sum(r << (10*i) for i, r in enumerate(o["rows"][o["garbage_rows"]:]))


def validate(turns, counts):
    # Check that the relaxed successor relation contains the observed
    # transition on every eligible adjacent pair, independent of refills.
    for x, y in zip(turns, turns[1:]):
        a, b = x["observation"], y["observation"]
        if not low(a):
            break
        d = a["remaining"] - b["remaining"]
        hole = ROW ^ a["rows"][a["garbage_rows"]-1]
        result = cap(b)
        candidates = successors(cap(a), hole, x["decision"]["piece"], True)
        assert any(n == d and sift(c) == result for n, c in candidates)
        counts["transitions"] += 1

    # Positive controls, not new games. Shift locked by whole bags to 155.
    # Keep exactly the upper garbage rows actually dug over the next six
    # moves and discard the rest. No refill or hidden queue data is needed
    # to witness the original placements clearing this miniature target.
    for i in range(1, len(turns)-6, 7):
        chunk = turns[i:i+7]
        if any(not low(x["observation"]) for x in chunk):
            continue
        o, d = chunk[0]["observation"], chunk[0]["decision"]
        if not o["hold"] or (155 - i) % 7:
            continue
        rem = min(o["garbage_rows"], o["remaining"] - chunk[-1]["observation"]["remaining"])
        if rem <= 0:
            continue
        cut = o["garbage_rows"] - rem
        mini = dict(o, remaining=rem, garbage_rows=rem, locked=155,
                    rows=o["rows"][cut:] + [0]*cut)
        supply = [o["hold"], o["current"], *o["next"]]
        upper = min(6, 7-supply.count("O"))
        assert not impossible(mini, upper), (o, rem)
        assert not impossible(mini, upper, force=dict(d, row=d["row"] - cut)), (o, rem, d)
        counts["positive_cases"] += 1
        counts[f"remaining_{rem}"] += 1


def historical(play):
    # Actual v0.3.0 Flux witness. Compare compiled decisions, gate, and path
    # rewrites to the frozen 159-spawn reference and the 195-spawn field log.
    raw = subprocess.check_output([play, "--strategy", "flux", "--seed", "15818451016100473251",
                                   "--trace", "--uniform", "--limit", "161"])
    *turns, end = map(json.loads, raw.splitlines())
    assert end["status"] == "finish" and end["pieces"] == 159
    assert [t["decision"] for t in turns] == [
        x["decision"] for x in events("flux-2pps") if x["event"] == "decision"]
    for m in turns:
        o = m["observation"]
        assert low(o) and not impossible(o, m["upper_161"])
        assert not impossible(o, m["upper_161"], force=m["decision"])
    assert sum(len(t["decision"]["inputs"]) for t in turns) == 729
    info = {}
    with subprocess.Popen(["node", Path(__file__).with_name("glide.mjs")],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for label, rows in [("uniform_159", turns), ("field_195", None)]:
            if rows is None:
                field = events("field-100l")
                rows = [dict(observation=o, decision=d) for o, d in zip(
                    [x["observation"] for x in field if x["event"] == "request"],
                    [x["decision"] for x in field if x["event"] == "decision"], strict=True)]
            paths = list(motion(proc, rows))
            assert all(isinstance(p, list) for p in paths)
            revised = list(rewrite(rows, paths))
            if label == "uniform_159":
                assert independent(turns, end) == independent(revised, end) == 159
            info[label] = dict(locks=len(rows), keys=sum(len(x["decision"]["inputs"]) for x in rows),
                               modified_keys=sum(len(x["decision"]["inputs"]) for x in revised),
                               max_before=max(p[0] for p in paths), max_after=max(p[2] for p in paths),
                               sensitive_before=sum(p[1] for p in paths),
                               sensitive_after=sum(p[3] for p in paths))
        proc.stdin.close()
        assert proc.wait() == 0
    return info


def safety(folder, play, limit=N):
    info = historical(play)
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    counts = Counter()
    with ZipFile(folder / "games.zip") as z:
        for i in range(limit):
            for arm in ARMS:
                turns, end = check(z.read(name(i, arm)), seeds[i], arm)
                validate(turns, counts)
    info["stress"] = counts
    print(info)
    (folder / "safety.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    assert __debug__
    safety(Path(sys.argv[1]), sys.argv[2])

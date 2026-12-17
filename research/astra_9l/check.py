"""Audit the JSONL cohort traces, independent of the policy and Rust bag tracker."""
import argparse
import gzip
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIECES = "IOTSZJL"


def audit(path):
    with gzip.open(path, "rt") as f:
        header, *turns, end = map(json.loads, f)
    seed, goal, prefix, search, arm, *mode = header["args"]
    goal, prefix = int(goal), int(prefix)
    assert end["status"] == "finish" and end["cleared"] == goal
    assert len(turns) == prefix + end["pieces"]
    queue, old_hold, left, draws = [], None, set(PIECES), 0
    for i, t in enumerate(turns):
        q = [t["cur"], *t["q"]]
        assert len(q) == 6 and t["turn"] == i
        new = 6 if i == 0 else 1 + (old_hold is None and t["hold"] is not None)
        assert q[:6-new] == queue[new:]
        for p in q[-new:]:
            left.remove(p)
            if not left:
                left = set(PIECES)
        draws += new
        assert t["mask"] == sum(1 << PIECES.index(p) for p in left)
        assert t["draws"] == draws
        assert t["spawned"] - t["g"] == goal - t["remaining"]
        assert len(t["rows"]) == 20 and len(t["deadline"]) == 10
        assert 0 <= t["g"] <= 9 and all(r.bit_count() == 9 for r in t["rows"][:t["g"]])
        if goal == 9:
            assert t["spawned"] == 9
        if i == prefix:
            assert t["g"] == 9 and t["remaining"] == (9 if mode else goal)
        if i + 1 < len(turns):
            nxt = turns[i + 1]
            assert nxt["hold"] == (q[0] if "Hold" in t["path"] else t["hold"])
            ds = t["remaining"] - nxt["remaining"]
            # Each lock adds four cells. Spawned garbage contributes nine each.
            spawn = nxt["spawned"] - t["spawned"]
            cells = lambda state: sum(r.bit_count() for r in state["rows"]) + sum(c != " " for c in state["deadline"])
            removed = cells(t) + 4 + 9 * spawn - cells(nxt)
            assert removed % 10 == 0 and removed // 10 >= ds >= 0
            lines = removed // 10
            pre = t["g"] - ds
            refill = (9-pre if lines == 0 else int(ds > 0 and pre < 3))
            assert spawn == min(refill, goal-t["spawned"])
        old_hold, queue = t["hold"], q
    entry = turns[prefix].copy()
    for k in ("nodes", "path"):
        del entry[k]
    if mode:
        # Match the actual 100L baseline up to and including the chosen entry.
        index = path.name.split("-")[2]
        reference = ROOT / "raw" / f"transfer-debt-{index}-base.jsonl.gz"
        with gzip.open(reference, "rt") as stream:
            ref_header, *ref_turns, ref_end = map(json.loads, stream)
        assert ref_header["args"][0] == seed
        keys = ("rows", "deadline", "cur", "q", "hold", "draws", "mask", "g", "spawned")
        for i in range(prefix + 1):
            assert all(turns[i][key] == ref_turns[i][key] for key in keys)
            if i < prefix:
                assert turns[i]["path"] == ref_turns[i]["path"]
    return seed, goal, entry, len(turns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    seeds, entries, locks = {}, {}, 0
    for file in sorted((ROOT / "raw").glob("*.gz")):
        if args.replay:
            subprocess.run([args.replay.resolve(), "--replay"], check=True,
                           input=gzip.decompress(file.read_bytes()))
        seed, goal, entry, count = audit(file)
        cohort = file.name.split("-")[0]
        domain = {"natural":"transfer", "bridge":"formal"}.get(cohort, cohort)
        assert seeds.setdefault(seed, domain) == domain
        assert entries.setdefault((seed, goal), entry) == entry
        locks += count
    print(f"{len(seeds)} independent source seeds, {len(list((ROOT/'raw').glob('*.gz')))} traces, {locks} verified lock records")

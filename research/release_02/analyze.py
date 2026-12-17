"""Recalculate the paired comparison. Never draw, replace or reorder starts."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import mean, median
import sys

from collect import ARMS, N
from regression import ROOT, as_move, decode

sys.path.insert(0, str(ROOT / "research/bounded"))
from session import replay


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, arm, seed):
    *records, end = decode(gzip.decompress(path.read_bytes()))
    assert end["strategy"] == arm and end["seed"] == seed
    assert end["source"] == "reject" and end["bound"] is None and end["limit"] == 300
    assert end["status"] in {"finish", "limit", "topout", "no_move"}
    if end["status"] == "no_move":
        assert records.pop()["decision"]["action"] == "no_move"
    assert len(records) == end["pieces"] <= 300
    assert end["status"] != "finish" or end["cleared"] == 100
    assert end["status"] != "limit" or end["pieces"] == 300
    assert all(t["observation"]["locked"] == i for i, t in enumerate(records))
    return [as_move(t) for t in records], end


def at_limit(moves, end):
    # The next observation contains the counter immediately after lock 161.
    if len(moves) > 161:
        cleared = 100 - moves[161]["remaining"]
        status = "limit"
    else:
        cleared, status = end["cleared"], end["status"]
    return moves[:161] + [dict(status=status, cleared=cleared, pieces=min(len(moves), 161),
                               arm=end["strategy"], seed=end["seed"])]


def audit(games):
    from jstris_replay import simulator
    sys.path.insert(0, str(ROOT / "research/bounded_audit"))
    from audit_bounded_independent import replay_game_jstris, audit_tables
    sha = digest(Path(simulator.__file__))
    assert sha == "ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74"
    assert not any(audit_tables().values())
    checked = 0
    for game in games:
        raw = b"\n".join(json.dumps(row).encode() for row in game)
        result = replay_game_jstris(gzip.compress(raw))
        assert not result["ignored_inputs"] and not result["mismatches"], result
        checked += result["pieces"]
    return dict(simulator_sha256=sha, games=len(games), locks=checked,
                ignored_inputs=0, landing_mismatches=0)


def session_stats(games, rule):
    sessions = []
    for start in range(0, N, 5):
        starts, ends, left = replay(games[start:start+5], 180, 5, rule)
        sessions.append(dict(starts=len(starts), ends=ends, left_us=left))
    return sessions


def timings(values):
    ordered = sorted(values)
    return dict(median_us=median(values), p95_us=ordered[ceil(0.95*len(ordered))-1],
                p99_us=ordered[ceil(0.99*len(ordered))-1],
                over_250ms=sum(v > 250000 for v in values), decisions=len(values))


def analyze(data, out, independent, compare):
    out.mkdir(parents=True, exist_ok=True)
    draw = json.loads((data / "draw.json").read_bytes())
    assert len(draw["seeds"]) == N
    hashes = {"draw.json": digest(data / "draw.json")}
    by_arm = {a: [] for a in ARMS}
    rows = []
    for i, seed in enumerate(draw["seeds"]):
        opening = None
        for arm in ARMS:
            name = f"{i:02}-{arm}.jsonl.gz"
            hashes[name] = digest(data / name)
            moves, end = load(data / name, arm, seed)
            if compare:
                old, saved = load(compare / name, arm, seed)
                assert end == saved
                assert [{**x, "wall_us": 0} for x in moves] == [
                    {**x, "wall_us": 0} for x in old], (i, arm)
            if moves:
                fields = ("cur", "q", "hold", "rows", "mask", "g", "remaining", "deadline")
                first = [moves[0][key] for key in fields]
                if opening is None:
                    opening = first
                assert first == opening
            game = at_limit(moves, end)
            by_arm[arm].append(game)
            stop = next((m["turn"] for m in game[:-1] if m["non_o_upper"] < m["remaining"]), None)
            hit = game[-1]["status"] == "finish"
            assert not (hit and stop is not None)
            rows.append(dict(index=i, seed=seed, strategy=arm, status=end["status"],
                             locks=end["pieces"], cleared=end["cleared"],
                             cleared_161=game[-1]["cleared"], hit_161=int(hit), bound_at=stop,
                             decision_us=sum(m["wall_us"] for m in moves),
                             keys=sum(m["inputs"] for m in moves)))
    assert set(p.name for p in data.glob("*.jsonl.gz")) == set(hashes) - {"draw.json"}
    tables = {}
    base = [r for r in rows if r["strategy"] == "bc4"]
    for arm, games in by_arm.items():
        group = [r for r in rows if r["strategy"] == arm]
        finishes = [r["locks"] for r in group if r["status"] == "finish"]
        pairs = [r["locks"] - b["locks"] for r, b in zip(group, base)
                 if r["status"] == b["status"] == "finish"]
        delta = [r["cleared_161"] - b["cleared_161"] for r, b in zip(group, base)]
        tables[arm] = dict(
            outcomes=Counter(r["status"] for r in group), hits=sum(r["hit_161"] for r in group),
            mean_locks=mean(finishes) if finishes else None,
            median_locks=median(finishes) if finishes else None,
            min_locks=min(finishes) if finishes else None,
            max_locks=max(finishes) if finishes else None,
            mean_cleared_161=mean(r["cleared_161"] for r in group),
            mean_row_delta_vs_bc4=mean(delta),
            mean_lock_delta_vs_bc4=mean(pairs) if pairs else None,
            fewer_equal_more_locks_vs_bc4=[sum(d < 0 for d in pairs), pairs.count(0),
                                          sum(d > 0 for d in pairs)],
            time_through_161=timings([m["wall_us"] for g in games for m in g[:-1]]),
            sessions={rule: session_stats(games, rule) for rule in ("bound", "play")})
    with (out / "paired.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    def save(name, obj):
        (out / name).write_text(json.dumps(obj, indent=2) + "\n")
    save("hashes.json", hashes)
    save("summary.json", tables)
    if independent:
        save("physics.json", audit([g for games in by_arm.values() for g in games]))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("requires assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--independent", action="store_true")
    parser.add_argument("--compare", type=Path, help="original directory for a deterministic rerun check")
    args = parser.parse_args()
    analyze(args.data, args.output, args.independent, args.compare)

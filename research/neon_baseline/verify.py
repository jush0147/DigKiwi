"""Verify a paired regression archive and compare it with the frozen evidence."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from statistics import mean
import sys
from zipfile import ZipFile

from collect import CONTROL, ENGINE, HERE, KIND, LEGACY, PREVIOUS, WINNER, digest, inputs

sys.path.insert(0, str(HERE.parent / "bounded"))
from run import ARMS, STARTS, SESSIONS, jobs
from session import duration, replay, SLOT

SIMULATOR_SHA256 = "ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74"


def read(z, hashes, name):
    blob = z.read(name)
    assert digest(blob) == hashes[name], name
    return list(map(json.loads, gzip.decompress(blob).splitlines()))


def verify_winner(records):
    old = HERE.parent / "flux/evidence" / f"{WINNER}.jsonl.gz"
    with gzip.open(old) as f:
        _, *before, _ = map(json.loads, f)
    header, *after, end = records
    assert header["seed"] == WINNER and header["source"] == "uniform"
    assert len(before) == len(after) == end["pieces"] == 159
    assert end["status"] == "finish" and end["cleared"] == 100
    assert (inputs(before), inputs(after)) == (1011, 729)
    for a, b in zip(before, after):
        for k in ("rows", "deadline", "turn", "cur", "hold", "q", "mask", "g", "remaining"):
            assert a[k] == b[k], (a["turn"], k)
        assert a["selected"][:5] == b["selected"][:5]
    return dict(seed=WINNER, pieces=end["pieces"], cleared=end["cleared"],
                old_inputs=inputs(before), new_inputs=inputs(after),
                board_diffs=0, placement_diffs=0,
                paths_changed=sum(a["path"] != b["path"] for a, b in zip(before, after)),
                rating_changes=[[a["turn"], a["selected"][5], b["selected"][5]]
                                for a, b in zip(before, after) if a["selected"][5] != b["selected"][5]])


def game_delta(index, old, new):
    a, b = old[-1], new[-1]
    assert (a["arm"], a["seed"]) == (b["arm"], b["seed"])
    for game in (old, new):
        assert len(game) == game[-1]["pieces"] + 1 <= 162
        assert all(row["turn"] == t for t, row in enumerate(game[: - 1]))
        assert inputs(game[: - 1]) == sum(r["inputs"] for r in game[: - 1])
    for k in ("rows", "cur", "hold", "q", "mask", "remaining"):
        assert old[0][k] == new[0][k]
    if b["arm"] == "tilt" and b["seed"] == CONTROL:
        assert (a["status"], a["pieces"], a["cleared"]) == ("topout", 109, 38)
        assert (b["status"], b["pieces"], b["cleared"]) == ("limit", 161, 38)
        assert new[103]["path"] == "[Hold, CCW, Left, Left, Left]"
        assert new[104]["deadline"] == [" "] * 10

    def bound(g):
        return next((r["turn"] for r in g[: - 1] if r["non_o_upper"] < r["remaining"]), None)

    first = next((x["turn"] for x, y in zip(old[: - 1], new[: - 1])
                  if x["selected"][:5] != y["selected"][:5]), None)
    return dict(index=index, arm=b["arm"], seed=b["seed"],
                old_status=a["status"], new_status=b["status"],
                old_locks=a["pieces"], new_locks=b["pieces"],
                old_digs=a["cleared"], new_digs=b["cleared"],
                old_inputs=inputs(old[: - 1]), new_inputs=inputs(new[: - 1]),
                old_bound=bound(old), new_bound=bound(new), first_changed_choice=first,
                outcome_changed=int(a != b))


def summarize(games, changes):
    # Apply exactly the old chronological 180s/5-start clock, on one version only.
    sessions = [replay(games[i:i + STARTS], 180, STARTS, "bound")
                for i in range(0, len(games), STARTS)]
    scores = [g[-1]["cleared"] for g in games]
    assert len(sessions) == SESSIONS and len(games) == len(changes) == 300
    return dict(games=len(games), status=dict(Counter(g[-1]["status"] for g in games)),
                changed_outcomes=sum(c["outcome_changed"] for c in changes),
                changed_digs=sum(c["old_digs"] != c["new_digs"] for c in changes),
                changed_bound=sum(c["old_bound"] != c["new_bound"] for c in changes),
                changed_choices=sum(c["first_changed_choice"] is not None for c in changes),
                old_inputs=sum(c["old_inputs"] for c in changes),
                new_inputs=sum(c["new_inputs"] for c in changes),
                locks=sum(len(g) - 1 for g in games),
                mean=mean(scores), ge90=sum(d >= 90 for d in scores), best=max(scores),
                wins=scores.count(100), slow_locks=sum(duration(r) > SLOT for g in games for r in g[: - 1]),
                sessions=len(sessions), session_wins=sum("finish" in ends for _, ends, _ in sessions),
                starts=sum(len(s) for s, _, _ in sessions),
                full_slots=sum(t >= 161 * SLOT for s, _, _ in sessions for t in s))


def physics_check(winner, games):
    # The independent verifier needs only the reconstructor's geometry module.
    sys.path.insert(0, str(HERE.parent / "bounded_audit"))
    from jstris_replay import simulator
    from audit_bounded_independent import audit_bound_soundness, audit_tables, replay_game_jstris
    sha = digest(Path(simulator.__file__).read_bytes())
    assert sha == SIMULATOR_SHA256, "Use the pinned jstris-replay-reconstructor revision"
    tables = audit_tables()
    bound = audit_bound_soundness()
    assert not any(tables.values()) and bound == {"exhaustive_cases_checked": 28575, "mismatches": 0}
    # Convert the hunt header and ending to the bounded trace format. The
    # original 159 run happened to have a legal non-SZ/ZS opening.
    _, *moves, end = winner
    raw = b"\n".join(json.dumps(r).encode() for r in moves + [dict(end, arm="flux", seed=WINNER)])
    win = replay_game_jstris(gzip.compress(raw))
    assert not win["ignored_inputs"] and not win["mismatches"]
    locks = ignored = mismatches = count = 0
    for blob in games:
        checked = replay_game_jstris(blob)
        count += 1
        locks += checked["pieces"]
        ignored += checked["ignored_inputs"]
        mismatches += len(checked["mismatches"])
    assert count == 900 and ignored == mismatches == 0, (count, ignored, mismatches)
    return dict(simulator_sha256=sha, tables=tables, bound=bound, flux_159=win,
                games=count, locks=locks, ignored_inputs=ignored, landing_mismatches=mismatches)


def verify(archive, output, independent):
    output.mkdir(parents=True, exist_ok=True)
    saved = output / "summary.json"
    archive_sha = digest(archive.read_bytes())
    if saved.exists() and json.loads(saved.read_bytes()).get("archive_sha256") != archive_sha:
        raise ValueError("Use a separate directory for each archive")
    with ZipFile(archive) as current, ZipFile(PREVIOUS) as previous:
        m = json.loads(current.read("manifest.json"))
        old = json.loads(previous.read("draw.json"))
        old_hashes = json.loads(previous.read("hashes.json"))
        assert m["source_archive"] == digest(PREVIOUS.read_bytes())
        assert m["kind"] == KIND and m["engine"] == ENGINE and m["original"] == old["commit"] == LEGACY
        assert m["configs"] == {"bounded": "reject", "flux-159": "uniform 161 on margin"}
        names = [f"corrected-{i:03}-{a}.jsonl.gz" for i in range(300) for a in ARMS]
        assert set(m["hashes"]) == {"flux-159.jsonl.gz", *names}
        assert sorted(current.namelist()) == sorted(["manifest.json", *m["hashes"]])
        winner = read(current, m["hashes"], "flux-159.jsonl.gz")
        trace = output / f"{WINNER}.jsonl.gz"
        if trace.exists() and digest(trace.read_bytes()) != m["hashes"]["flux-159.jsonl.gz"]:
            raise ValueError("Refusing to overwrite a different Flux trace")
        summary = dict(kind=KIND, engine=ENGINE, original=LEGACY, archive_sha256=archive_sha,
                       flux_159=verify_winner(winner), corrected={})
        seeds = [str(seed) for k, i, seed, a in jobs(old["key"]) if k == "blind" and a == "flux"]
        assert len(set(seeds)) == len(seeds) == 300
        changes = []
        for a in ARMS:
            games = []
            for i, seed in enumerate(seeds):
                before = read(previous, old_hashes, f"blind-{i:03}-{a}.jsonl.gz")
                after = read(current, m["hashes"], f"corrected-{i:03}-{a}.jsonl.gz")
                assert (after[-1]["seed"], after[-1]["arm"]) == (seed, a)
                changes.append(game_delta(i, before, after))
                games.append(after)
            summary["corrected"][a] = summarize(games, changes[-len(games):])
        if independent:
            physics = physics_check(winner, (current.read(name) for name in names))
            physics["archive_sha256"] = archive_sha
            (output / "physics.json").write_text(json.dumps(physics, indent=2) + "\n")
        trace.write_bytes(current.read("flux-159.jsonl.gz"))
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        with (output / "paired.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=changes[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(changes)
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--independent", action="store_true")
    verify(**vars(ap.parse_args()))

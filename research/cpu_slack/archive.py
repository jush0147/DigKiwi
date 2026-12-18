"""Pack traces, time the offline path pass, and cross-check both sets of inputs."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from collect import N, ARMS
from gate import low, impossible

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "release_02"))
from regression import as_move, decode
sys.path.insert(0, str(HERE.parent / "bounded_audit"))


def name(i, arm):
    return f"{i:03}-{arm}.jsonl.gz"


def check(blob, seed, arm):
    *turns, end = decode(gzip.decompress(blob))
    assert end["seed"] == seed and end["strategy"] == arm
    assert end["source"] == "reject" and end["limit"] == 161 and end["bound"] is None
    assert end["status"] in {"finish", "limit", "topout", "no_move"}
    if end["status"] == "no_move":
        assert turns.pop()["decision"]["action"] == "no_move"
    assert len(turns) == end["pieces"] <= 161
    assert end["status"] != "finish" or end["cleared"] == 100
    assert end["status"] != "limit" or len(turns) == 161
    return turns, end


def rewrite(turns, annotations):
    assert len(turns) == len(annotations)
    for t, annotation in zip(turns, annotations):
        if isinstance(annotation, list) and annotation[4]:
            d = dict(t["decision"], inputs=annotation[4])
            yield dict(t, decision=d)
        else:
            yield t


def independent(turns, end):
    from audit_bounded_independent import replay_game_jstris
    game = [as_move(t) for t in turns] + [dict(end, arm=end["strategy"])]
    raw = b"\n".join(json.dumps(r).encode() for r in game)
    result = replay_game_jstris(gzip.compress(raw, compresslevel=1, mtime=0))
    assert not result["ignored_inputs"] and not result["mismatches"], result
    return result["pieces"]


def motion(proc, turns):
    # Only the current observation and proposed move cross the IPC boundary.
    # Limit write batches so neither side can deadlock on a full pipe.
    for i in range(0, len(turns), 8):
        batch = turns[i:i+8]
        for t in batch:
            obj = {k: t[k] for k in ("observation", "decision")}
            proc.stdin.write(json.dumps(obj).encode() + b"\n")
        proc.stdin.flush()
        for _ in batch:
            yield json.loads(proc.stdout.readline())


def shield_check(original, alternate):
    assert original[0]["observation"] == alternate[0]["observation"]
    safe = True
    for x, y in zip(original, alternate):
        assert x["observation"] == y["observation"]
        o = x["observation"]
        safe &= low(o)
        if x["decision"] != y["decision"]:
            assert safe
            assert impossible(o, x["upper_161"], budget=100_000, force=x["decision"])
            return o["locked"]
    assert len(original) == len(alternate)
    return None


def audit(folder, raw=None, compare=None, limit=N):
    from jstris_replay import simulator
    from audit_bounded_independent import audit_tables
    digest = sha256(Path(simulator.__file__).read_bytes()).hexdigest()
    assert digest == "ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74"
    assert not any(audit_tables().values())
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    assert len(seeds) == len(set(seeds)) == N
    if raw:
        assert (folder / "draw.json").read_bytes() == (raw / "draw.json").read_bytes()
        assert limit != N or len(list(raw.glob("*.jsonl.gz"))) == N * len(ARMS)
    counts = Counter(ignored_inputs=0, mismatches=0)
    divergences = {}
    with ZipFile(folder / "games.zip", "w" if raw else "r") as archive, subprocess.Popen(
            ["node", HERE / "glide.mjs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for i, seed in enumerate(seeds[:limit]):
            runs = {}
            for arm in ARMS:
                filename = name(i, arm)
                blob = (raw / filename).read_bytes() if raw else archive.read(filename)
                turns, end = check(blob, seed, arm)
                runs[arm] = turns
                assert turns[0]["observation"] == runs["flux"][0]["observation"]
                if compare:
                    other, summary = check((compare / filename).read_bytes(), seed, arm)
                    assert summary == end
                    assert [dict(t, wall_us=0) for t in other] == [dict(t, wall_us=0) for t in turns]
                notes = list(motion(proc, turns))
                if raw:
                    archive.writestr(filename, blob)
                    archive.writestr("path-" + filename, gzip.compress(
                        json.dumps(notes, separators=(",", ":")).encode(), mtime=0))
                else:
                    stored = json.loads(gzip.decompress(archive.read("path-" + filename)))
                    def strip(rows):
                        return [v[:5] if isinstance(v, list) else v for v in rows]
                    assert strip(stored) == strip(notes)
                counts["games"] += 1
                counts["static_plan_errors"] += sum(isinstance(n, dict) for n in notes)
                counts["original"] += independent(turns, end)
                counts["glide"] += independent(rewrite(turns, notes), end)
            delta = shield_check(runs["kite"], runs["shield"])
            if delta is not None:
                divergences[i] = delta
            if i % 10 == 0:
                print(i, counts, flush=True)
        proc.stdin.close()
        assert proc.wait() == 0
    result = dict(simulator_sha256=digest, counts=counts, rejected_first_kite_actions=divergences,
                  games_sha256=sha256((folder / "games.zip").read_bytes()).hexdigest())
    if raw:
        (folder / "physics.json").write_text(json.dumps(result, indent=2) + "\n")
    else:
        assert json.loads(json.dumps(result)) == json.loads((folder / "physics.json").read_bytes())
    print(counts)


if __name__ == "__main__":
    assert __debug__
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--raw", type=Path, help="create an archive from this raw directory")
    parser.add_argument("--compare", type=Path, help="check a second simulation, disregarding clocks")
    audit(**vars(parser.parse_args()))

"""Archive blind trajectories and audit all moves with the previous physics tools."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

from draw import SIZES, N, name, check, jobs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cpu_slack"))
import archive


def split(blob, seed, arm):
    raw = gzip.decompress(blob)
    end = check(raw, seed, arm)
    lines = raw.splitlines()[:-1]
    turns = list(map(json.loads, lines))
    if end["status"] == "no_move":
        assert turns.pop()["decision"]["action"] == "no_move"
    assert len(turns) == end["pieces"]
    assert (end["status"] == "finish") == (end["cleared"] == 100)
    return turns, end, lines


def project(turns, end):
    if len(turns) <= 161:
        return dict(end, limit=161)
    return dict(end, limit=161, pieces=161, status="limit",
                cleared=100-turns[161]["observation"]["remaining"])


def node(path):
    return subprocess.Popen(["node", path], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def audit(folder, raw=None, compare=None, follow=False):
    from jstris_replay import simulator
    from audit_bounded_independent import audit_tables
    digest = sha256(Path(simulator.__file__).read_bytes()).hexdigest()
    assert digest == "ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74"
    assert not any(audit_tables().values())
    draw = (folder / "draw.json").read_bytes()
    seeds = json.loads(draw)["seeds"]
    assert len(seeds) == len(set(seeds)) == N
    assert json.loads(draw)["sizes"] == SIZES
    if raw:
        assert draw == (raw / "draw.json").read_bytes()
    counts = Counter(ignored_inputs=0, mismatches=0)
    opening = {}
    hidden = {}
    output = folder / "games.zip"
    tmp = output.with_suffix(".partial")
    with ZipFile(tmp if raw else output, "w" if raw else "r") as z, \
            node(archive.HERE / "glide.mjs") as glide, node(HERE / "suffix.mjs") as suffix:
        for i, arm in jobs():
            f = name(i, arm)
            while raw and follow and not (raw / f).is_file():
                time.sleep(2)
            blob = (raw / f).read_bytes() if raw else z.read(f)
            turns, end, _ = split(blob, seeds[i], arm)
            assert turns[0]["observation"] == opening.setdefault(i, turns[0]["observation"])
            if compare:
                other, summary, _ = split((compare / f).read_bytes(), seeds[i], arm)
                assert summary == end
                assert [dict(t, wall_us=0) for t in other] == [dict(t, wall_us=0) for t in turns]
            notes = list(archive.motion(glide, turns))
            if raw:
                z.writestr(f, blob)
                z.writestr("path-" + f, gzip.compress(
                    json.dumps(notes, separators=(",", ":")).encode(), mtime=0))
            else:
                stored = json.loads(gzip.decompress(z.read("path-" + f)))
                def strip(rows):
                    return [v[:5] if isinstance(v, list) else v for v in rows]
                assert strip(stored) == strip(notes)
            counts["games"] += 1
            counts["static_plan_errors"] += sum(isinstance(n, dict) for n in notes)
            counts["locks"] += len(turns)
            at161 = project(turns, end)
            counts["original161"] += archive.independent(turns[:161], at161)
            counts["glide161"] += archive.independent(
                archive.rewrite(turns[:161], notes[:161]), at161)
            late = [dict(t, glide=n[4] if isinstance(n, list) else None)
                    for t, n in zip(turns[160:], notes[160:], strict=True)]
            suffix.stdin.write(json.dumps(dict(suffix=late, cleared=end["cleared"])).encode()+b"\n")
            suffix.stdin.flush()
            extra = json.loads(suffix.stdout.readline())
            assert extra["checked"] == len(late)
            if extra["unavailable"]:
                hidden[f] = extra["unavailable"]
                assert end["status"] != "finish"
            counts["after161"] += max(len(late)-1, 0)
            if counts["games"] % 100 == 0:
                print(counts, flush=True)
        for proc in (glide, suffix):
            proc.stdin.close()
            assert proc.wait() == 0
        assert len(set(z.namelist())) == len(z.namelist()) == 2*sum(SIZES.values())
    assert counts["locks"] == counts["original161"] + counts["after161"]
    if raw:
        assert len(list(raw.glob("*.jsonl.gz"))) == sum(SIZES.values())
        tmp.replace(output)
    result = dict(simulator_sha256=digest, counts=counts, hidden_locks=hidden,
                  games_sha256=sha256(output.read_bytes()).hexdigest())
    if raw:
        (folder / "physics.json").write_text(json.dumps(result, indent=2)+"\n")
    else:
        assert result == json.loads((folder / "physics.json").read_bytes())
    print(counts)


if __name__ == "__main__":
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--raw", type=Path, help="create the archive instead of verifying it")
    p.add_argument("--follow", action="store_true", help="wait for assignments in order")
    p.add_argument("--compare", type=Path, help="check another simulation except for elapsed time")
    audit(**vars(p.parse_args()))

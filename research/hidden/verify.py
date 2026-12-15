"""Regenerate the candidates and verify their exact hidden-layer deltas."""

import csv
import gzip
import json
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from brain import make, parent_weights
from phase import make as phase_make

root = Path(__file__).resolve().parent


def main():
    source = parent_weights()
    parent = source.splitlines()
    selected = make(source, "contours", 0.8)
    assert sha256(selected).hexdigest() == (
        "3a133360dd797d03ce0cf948201fa06d3121ce20777276864aae842395976807"
    )
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(root / "local_edits.py"), tmp], check=True)
        with (root / "results.csv").open() as f:
            rows = list(csv.DictReader(f))
        assert len({r["variant"] for r in rows}) == len(rows)
        for r in rows:
            name = r["variant"]
            if r["group"] == "local":
                model = (Path(tmp) / name / "models/spatial_bc4.txt").read_bytes()
            else:
                family, value = name.split("-")
                generator = phase_make if r["group"] == "phase" else make
                model = generator(source, family, float(value))
            assert sha256(model).hexdigest() == r["model_sha256"], name
            lines = model.splitlines()
            assert lines[:6] == parent[:6] and lines[536:] == parent[536:], name
            changes = [
                sum(a != b for a, b in zip(u.split(), v.split(), strict=True))
                for u, v in zip(parent, lines, strict=True)
            ]
            counts = (
                changes[6],
                sum(changes[7:471]),
                changes[471],
                sum(changes[472:536]),
            )
            assert sum(counts) > 0 and counts == tuple(
                int(r[k]) for k in ("b1", "w1", "b2", "w2")
            ), name
            if model == selected:
                found.append(r)
    assert len(found) == 1
    r = found[0]
    for mode in ["result", "full", "audit"]:
        raw = gzip.decompress((root / (mode + ".jsonl.gz")).read_bytes())
        head, *moves, end = map(json.loads, raw.splitlines())
        assert head["seed"] == "1234567" and head["source"] == "uniform"
        assert head["panel"] == "margin" and head["cache"] == "on"
        assert head["audit"] == (mode == "audit")
        if mode == "result":
            stop = moves.pop()["stop"]
            assert head["limit"] == 161 and sha256(raw).hexdigest() == r["cap_sha256"]
            assert end["status"] == r["status"] == "excluded"
            assert int(r["locks"]) == end["pieces"] == len(moves)
            assert int(r["dug"]) == end["cleared"] == 100 - stop["remaining"]
            assert stop["non_o_upper"] < stop["remaining"]
            prefix = moves
        else:
            assert (
                end["status"] == "finish"
                and end["cleared"] == 100
                and int(r["full_finish"]) == end["pieces"]
            )
            if mode == "full":
                full = moves
                assert len(full) == end["pieces"]
                for i, m in enumerate(prefix):
                    assert all(
                        m[k] == full[i][k]
                        for k in (
                            "rows",
                            "q",
                            "hold",
                            "mask",
                            "path",
                            "selected",
                            "panel",
                            "top",
                        )
                    )
                assert all(
                    v == full[len(prefix)][k]
                    for k, v in stop.items()
                    if k != "non_o_upper"
                )
            else:
                for m in moves:
                    assert m["path"] == full[m["turn"]]["path"]
    print(
        "Verified",
        len(rows),
        "candidate hashes and the archived logs for",
        r["variant"],
    )


if __name__ == "__main__":
    main()

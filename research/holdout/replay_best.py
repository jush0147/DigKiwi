"""Recheck a GH log pair, replay every move and re-search the runner audit turns."""

import gzip
import json
import subprocess
import sys
from pathlib import Path

from build import REL
from frozen import HASHES, RUNNER, digest
from run_holdout import compare


def verify(tree, bins, logs, row):
    assert __debug__
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=tree, text=True
        ).strip()
        == RUNNER
    )
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=tree, check=True)
    sys.path.insert(0, str(tree / "research/astra_joint"))
    import analyze as checker

    sys.path.pop(0)
    name = row["model"]
    base = f"{row['index']}-{name}"
    full, cap = [
        gzip.decompress((logs / f"{base}-{mode}.gz").read_bytes())
        for mode in ("full", "161")
    ]
    computed = compare(full, cap, row["seed"], checker)
    assert all(row[k] == v for k, v in computed.items())
    if bins is None:
        raw = (logs / f"{base}-audit.gz").read_bytes()
        raw = gzip.decompress(raw)
    else:
        directory = bins / name
        exe = directory / "digkiwi-hunt"
        assert (
            digest((directory / REL).read_bytes()) == row["model_hash"] == HASHES[name]
        )
        assert digest(exe.read_bytes()) == row["binary"]
        exe.chmod(0o755)
        raw = subprocess.run(
            ["./digkiwi-hunt", row["seed"], "uniform", "audit", "on", "margin"],
            cwd=directory,
            input=full,
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
    header, *turns, end = map(json.loads, full.splitlines())
    h, *samples, last = map(json.loads, raw.splitlines())
    assert h == dict(header, audit=True)
    assert last == dict(end, cpu_us=last["cpu_us"])
    tail = next((t["turn"] for t in turns if t["remaining"] == t["g"]), None)
    expected = [t for t in turns if t["turn"] in (0, 60, 120, tail)]
    assert [checker.stable(t) for t in samples] == [checker.stable(t) for t in expected]
    if bins is not None:
        (logs / f"{base}-audit.gz").write_bytes(gzip.compress(raw, mtime=0))
    print(
        base,
        row["seed"],
        last["pieces"],
        [t["turn"] for t in samples],
        digest(raw),
        flush=True,
    )


def best(rows):
    for stage, name in sorted({(r["cohort"], r["model"]) for r in rows}):
        yield min(
            (r for r in rows if (r["cohort"], r["model"]) == (stage, name)),
            key=lambda r: (r["full_status"] != "finish", r["pieces"], r["index"]),
        )


if __name__ == "__main__":
    tree, bins, logs, games = map(Path, sys.argv[1:5])
    opener = gzip.open if games.suffix == ".gz" else open
    with opener(games, "rt") as f:
        for row in best([json.loads(line) for line in f]):
            if len(sys.argv) == 5 or row["cohort"] == sys.argv[5]:
                verify(
                    tree.resolve(),
                    None if str(bins) == "-" else bins.resolve(),
                    logs.resolve(),
                    row,
                )

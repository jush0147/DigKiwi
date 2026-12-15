"""Reconstruct the submitted networks and check the original runner logs."""

import csv
import gzip
import json
import sys
from hashlib import sha256
from pathlib import Path

import balance
import circuit
import closing
import compact
import matching
import packing
import pressure

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULES = {
    "compact": compact,
    "closing": closing,
    "packing": packing,
    "pressure": pressure,
    "rebuild": circuit,
    "balance": balance,
    "fixed": matching,
}


def digest(raw):
    return sha256(raw).hexdigest()


def trace(data, mode):
    h, *turns, result = map(json.loads, data.splitlines())
    cap = mode == "161"
    assert h == {
        "seed": "1234567",
        "source": "uniform",
        "panel": "margin",
        "cache": "on",
        "policy": "bc4-h10-b36-m-v1",
        "limit": 161 if cap else None,
        "audit": mode == "audit",
    }
    stop = None
    if result["status"] == "excluded":
        assert cap
        stop = turns.pop()["stop"]
        assert stop["remaining"] == 100 - result["cleared"] > stop["non_o_upper"]
        assert stop["turn"] == len(turns)
    else:
        assert result["status"] == "finish" and result["cleared"] == 100
        if cap:
            assert result["pieces"] <= 161
    if mode != "audit":
        assert len(turns) == result["pieces"]
        for i, t in enumerate(turns):
            assert t["turn"] == i and len(t["q"]) == 5
            assert not cap or t["remaining"] <= t["non_o_upper"]
            if i:
                assert turns[i - 1]["remaining"] - t["remaining"] in (0, 1)
    return turns, stop, result


def stable(t):
    p = t["profile"]
    return {**t, "profile": {**p, "stages": [[s, n, v] for s, _, n, v in p["stages"]]}}


def compare(cap, data, audit=None):
    short, stop, result = trace(cap, "161")
    full, _, end = trace(data, "full")
    for i, t in enumerate(short):
        assert stable(t) == {**stable(full[i]), "non_o_upper": t["non_o_upper"]}, i
    if stop:
        assert all(
            full[len(short)][k] == v for k, v in stop.items() if k != "non_o_upper"
        )
    else:
        assert len(short) == len(full)
    if audit:
        checks, _, final = trace(audit, "audit")
        assert final["pieces"] == len(full)
        assert {0, 60, 120}.issubset(t["turn"] for t in checks)
        for t in checks:
            assert stable(t) == stable(full[t["turn"]])
    return result, end


def rebuild(row):
    mod = MODULES[row["family"]]
    return mod.make(row["base"], row["plan"].split())


def verify_row(row, cap, data, previous):
    assert [digest(cap), digest(data)] == [row["cap_sha256"], row["full_sha256"]]
    result, end = compare(cap, data)
    _, stop, _ = trace(cap, "161")
    full, _, _ = trace(data, "full")
    assert result["status"] == row["status"]
    assert result["pieces"] == int(row["locks"]) and result["cleared"] == int(
        row["dug"]
    )
    assert end["pieces"] == int(row["finish"])
    if stop:
        assert int(row["remaining"]) == stop["remaining"]
        assert int(row["upper"]) == stop["non_o_upper"]
    assert int(row["at161"]) == (
        100 - full[161]["remaining"] if len(full) > 161 else 100
    )
    for lines in range(10, 101, 10):
        lock = next(
            (t["turn"] for t in full if t["remaining"] == 100 - lines), len(full)
        )
        assert int(row[f"L{lines}"]) == lock
    first = next(
        (
            str(i)
            for i, (x, y) in enumerate(zip(full, previous), 1)
            if x["path"] != y["path"]
        ),
        "",
    )
    assert row["first_change"] == first


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    with (HERE / "results.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert rows and len({r["id"] for r in rows}) == len(rows)
    picked = [r for r in rows if r["selected"] == "yes"]
    assert len(picked) == 1
    winner = picked[0]
    assert int(winner["finish"]) == min(int(r["finish"]) for r in rows)
    previous = trace(
        gzip.decompress((HERE.parent / "hidden/full.jsonl.gz").read_bytes()), "full"
    )[0]
    for r in rows:
        model = rebuild(r)
        assert digest(model) == r["sha256"], r["id"]
        if r == winner:
            assert model == (ROOT / "models/spatial_bc4.txt").read_bytes()
        if len(sys.argv) > 1:
            raw = [
                gzip.decompress(
                    (Path(sys.argv[1]) / r["id"] / (s + ".jsonl.gz")).read_bytes()
                )
                for s in ("161", "full")
            ]
            verify_row(r, *raw, previous)
    cap, full, audit = [
        gzip.decompress((HERE / (s + ".jsonl.gz")).read_bytes())
        for s in ("161", "full", "audit")
    ]
    verify_row(winner, cap, full, previous)
    result, end = compare(cap, full, audit)
    assert result["status"] == winner["status"] and result["pieces"] == int(
        winner["locks"]
    )
    assert result["cleared"] == int(winner["dug"]) and end["pieces"] == int(
        winner["finish"]
    )
    print(len(rows), "circuits verified. Selected", winner["id"], result, end)


if __name__ == "__main__":
    main()

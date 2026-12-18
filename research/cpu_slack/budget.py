"""Exploratory time needed to fit a second attempt. Uses no synthetic hits."""
from statistics import mean
from zipfile import ZipFile
import json
import sys
from pathlib import Path

from archive import ARMS
from calibrate import quant
from clock_model import Clock, session
from report import load, rates


def needed(games, rule, c):
    # Time for a failed first attempt and a complete second path, including
    # setup twice. Use actual *blind* second path length and cost only for
    # accounting. No rule has access to the second observation stream.
    totals, first_times = [], []
    unavailable = 0
    proof = rule == "gate"
    for i in range(0, len(games), 2):
        a, b = games[i:i+2]
        start, *later = session([a, b], rule, c)
        if not later or any(c.unsafe(m) for m in b["moves"]):
            unavailable += 1
            continue
        assert start["reason"] in ("gate", "bound", "limit")
        first = c.seconds * 1000 - later[0]["left_before"]
        second = c.setup + sum(c.price(m, proof) for m in b["moves"])
        first_times.append(first / 1000)
        totals.append((first + second) / 1000)
    return dict(unavailable=unavailable, first_s=mean(first_times),
                seconds_p50_p90_p95_max=[quant(totals, q) for q in (.5, .9, .95, 1)],
                fit={str(t): sum(x <= t for x in totals)
                     for t in [180, 185, 190, 195, 200, 210, 240, 270, 300]})


def budget(folder):
    risk = rates()
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    output = {}
    with ZipFile(folder / "games.zip") as z:
        for a in ARMS:
            games = [load(z, i, a, seed, risk) for i, seed in enumerate(seeds)]
            assert all(g["status"] == "limit" and len(g["moves"]) == 161 for g in games)
            # Keep the cap at two, using a long accounting horizon to measure
            # the total without censoring any second game due to the clock.
            output[a] = {
                key: needed(games, rule, Clock(seconds=600, **args))
                for key, rule, args in [
                    ("no_stop", "play", {}), ("bound", "bound", {}), ("gate", "gate", {}),
                    ("2pps", "gate", dict(pps=2)), ("30s_setup", "gate", dict(setup=30000)),
                    ("5ms_less_per_key", "gate", dict(key=52.41)),
                    ("instant_compute", "gate", dict(speed=0)),
                    ("slow_cpu", "gate", dict(speed=5.4)),
                    ("slow_input", "gate", dict(key=70, contact=70))
                ]
            }
    (folder / "budget.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    budget(Path(sys.argv[1]))

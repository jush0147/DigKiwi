"""Exploratory Q(t) sensitivity and paired uncertainty under alternative contact models."""
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from archive import ARMS, name
from clock_model import Clock, session
from report import load, paired, rates
from statistics import mean


def chance(first, rule, d, clock, empirical, risk):
    # This dummy start reads no observation or outcome from the second game.
    # Session's admission test depends only on the first and remaining budget.
    dummy = dict(moves=[], status="limit", i=first["i"] + 1)
    starts = session([first, dummy], rule, clock)
    if len(starts) < 2 or starts[1]["left_before"] < clock.setup + 1000*d:
        return 0
    if not empirical:
        return 1
    prob = 1.
    for m in first["moves"][:starts[0]["played"]]:
        prob *= 1 - risk.get(m[6 + int(clock.glide)], int(m[6 + int(clock.glide)] > 0))
    return prob


def study(folder):
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    risk = rates()
    starts = {arm: [] for arm in ARMS}
    with ZipFile(folder / "games.zip") as z:
        for i in range(0, len(seeds), 2):
            for arm in ARMS:
                starts[arm].append(load(z, i, arm, seeds[i], risk))
    summary = {}
    for label, clock, empirical in [
            ("main", Clock(), False),
            ("windows", Clock(contact=0), True),
            ("windows_raw", Clock(contact=0, glide=False), True),
            ("no_timeout", Clock(contact=0), False)]:
        res = {}
        scores = {}
        for arm in ARMS:
            for rule in ("bound", "gate"):
                key = arm + "/" + rule
                res[key] = {}
                for d in (90, 95, 100):
                    q = [chance(g, rule, d, clock, empirical, risk) for g in starts[arm]]
                    res[key][d] = mean(q)
                    if d == 95:
                        scores[key] = q
        for a, b in [("kite/gate", "kite/bound"), ("dart/gate", "dart/bound"),
                     ("dart/gate", "kite/gate"), ("shield/gate", "kite/gate")]:
            res[a+" minus "+b] = paired(scores[a], scores[b])
        summary[label] = res
    (folder / "opportunity.json").write_text(json.dumps(summary, indent=2)+"\n")


if __name__ == "__main__":
    study(Path(sys.argv[1]))

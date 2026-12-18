"""Recalculate all statistics using the frozen draw, elapsed times and routes."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import random
from statistics import mean
import sys
from zipfile import ZipFile

from archive import ARMS, N, check, name
from calibrate import field, quant
from clock_model import Clock, session
from gate import impossible, low

CLOCKS = {
    "main": Clock(), "original_paths": Clock(glide=False), "2pps": Clock(pps=2),
    "30s_setup": Clock(setup=30000), "slow_cpu": Clock(speed=5.4),
    "fast_cpu": Clock(speed=1.23), "slow_input": Clock(contact=70, key=70),
    "contact_55": Clock(contact=55), "contact_70": Clock(contact=70),
    "ideal_contact": Clock(contact=0), "five_minutes": Clock(seconds=300, cap=3)
}
RULES = ("play", "bound", "gate", "reserve")


def save_csv(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def paired(x, y):
    delta = [i-j for i, j in zip(x, y, strict=True)]
    n = len(delta)
    gen = random.Random(2579)
    boot = [sum(gen.choices(delta, k=n))/n for _ in range(10000)]
    return dict(delta=mean(delta), ci95=[quant(boot, q) for q in (.025, .975)],
                more_same_less=[sum(d > 0 for d in delta), delta.count(0),
                                sum(d < 0 for d in delta)])


def rates():
    # Exploratory only. Moving windows of the measured non-HD delays. Never
    # use an actual future time, route or piece to decide what to do.
    _, turns = field()
    taps = [k for t in turns for k in t["keys"][:-1]]
    return {n: mean(sum(taps[i:i+n])+3 >= 350 for i in range(len(taps)-n+1))
            for n in range(1, 12)}


def load(z, i, arm, seed, risk):
    filename = name(i, arm)
    turns, end = check(z.read(filename), seed, arm)
    paths = json.loads(gzip.decompress(z.read("path-" + filename)))
    moves = []
    safe = True
    bound = gate = len(turns)
    errors = sensitive = after = reroute = dropped = 0
    survival = [1., 1.]
    for j, (turn, p) in enumerate(zip(turns, paths, strict=True)):
        o = turn["observation"]
        assert o["locked"] == j
        safe &= low(o)
        b = turn["upper_161"] < o["remaining"]
        if b:
            bound = min(bound, j)
        g = b or (j < gate and safe and impossible(o, turn["upper_161"]))
        if g:
            gate = min(gate, j)
        keys = turn["decision"]["inputs"]
        err = isinstance(p, dict)
        if err:
            errors += 1
            p = [0, False, 0, False, None, 0]
        for k in range(2):
            n = p[2*k]
            survival[k] *= (0 if err else (1 - risk.get(n, int(n > 0))))
        sensitive += p[1]
        after += p[3]
        if p[4]:
            omitted = keys[0] == "Hold" and p[4][0] != "Hold"
            dropped += omitted
            reroute += p[4] != keys[int(omitted):]
        moves.append((turn["wall_us"], g, b, 100-o["remaining"], len(keys),
                      len(p[4] or keys), p[0], p[2], p[5], err))
    if end["status"] == "finish":
        assert gate == len(turns) and not errors
    assert gate <= bound
    row = dict(i=i, arm=arm, seed=seed, status=end["status"], locks=end["pieces"],
               digs=end["cleared"], hit=int(end["status"] == "finish"),
               bound=bound, gate=gate, keys=sum(m[4] for m in moves),
               glide=sum(m[5] for m in moves), redundant=dropped, reroutes=reroute,
               plan_errors=errors, gravity=sensitive, gravity_glide=after,
               long_raw=sum(m[6] >= 6 for m in moves), long_glide=sum(m[7] >= 6 for m in moves),
               survival_raw=survival[0], survival_glide=survival[1],
               seconds=sum(Clock().price(m, True) for m in moves)/1000)
    return dict(row=row, status=end["status"], moves=moves, i=i)


def analyze_arm(games, reference):
    rows = [g["row"] for g in games]
    digs = [r["digs"] for r in rows]
    moves = [m for game in games for m in game["moves"]]
    latencies = [m[0]/1000 for m in moves]
    est = [2.25 * (m[0] + m[8])/1000 + 15 for m in moves]
    kept = [r for r in rows if r["gate"] > 126]
    return dict(outcomes=Counter(g["status"] for g in games), hits=sum(r["hit"] for r in rows),
                avg=mean(digs), best=max(digs), p90=quant(digs, .90),
                ge90=sum(x >= 90 for x in digs), ge95=sum(x >= 95 for x in digs),
                kept126=len(kept), ge90_kept=sum(r["digs"] >= 90 for r in kept),
                paired=paired(digs, [g["row"]["digs"] for g in reference]),
                locks=len(moves), total={k: sum(r[k] for r in rows)
                    for k in ("keys", "glide", "redundant", "reroutes", "plan_errors", "gravity",
                              "gravity_glide", "long_raw", "long_glide")},
                means={k: mean(r[k] for r in rows)
                    for k in ("bound", "gate", "keys", "glide", "seconds",
                              "survival_raw", "survival_glide")},
                earlier=sum(r["gate"] < r["bound"] for r in rows),
                linux_ms=[quant(latencies, q) for q in (.5, .95, .99, 1)],
                projected_ms=[quant(est, q) for q in (.5, .95, .99, 1)],
                over250=sum(t > 250 for t in est), over500=sum(t > 500 for t in est),
                extra_ms_per_game=sum(max(t-250, 0) for t in est)/len(games),
                tail_before=Counter(m[6] for m in moves), tail_after=Counter(m[7] for m in moves))


def windows(games, rule, clock):
    assert len(games) % clock.cap == 0
    groups = [session(games[i:i+clock.cap], rule, clock) for i in range(0,len(games),clock.cap)]
    assigned = [x for g in groups for x in g]
    sacrificed = [games[x["index"]]["row"] for x in assigned if x["reason"] == "give_up"]
    def proxy(x):
        return x["reason"] in {"finish", "limit"} and games[x["index"]]["row"]["digs"] >= 90
    return groups, dict(sessions=len(groups), assigned=len(assigned),
        hits=sum(any(x["reason"] == "finish" for x in g) for g in groups),
        proxy90=sum(any(map(proxy, g)) for g in groups),
        outcomes=Counter(x["reason"] for x in assigned),
        gave_up90=sum(r["digs"] >= 90 for r in sacrificed),
        gave_up_hits=sum(r["hit"] for r in sacrificed),
        slots={str(d): sum(x["left_before"] >= clock.setup + d*1000 for x in assigned)
               for d in (90,95,100)})


def report(folder, limit=N):
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"][:limit]
    data = {a: [] for a in ARMS}
    risk = rates()
    records = []
    with ZipFile(folder / "games.zip") as z:
        for i, seed in enumerate(seeds):
            for arm in ARMS:
                game = load(z, i, arm, seed, risk)
                records.append(game["row"])
                data[arm].append(game)
    save_csv(folder / "paired.csv", records)
    summary = {"arms": {}, "clock_scenarios": {}, "contact_windows": risk}
    for arm, games in data.items():
        summary["arms"][arm] = analyze_arm(games, data["kite"])
    detailed = []
    for scenario, clock in CLOCKS.items():
        stats = {}
        for arm, games in data.items():
            stats[arm] = {}
            for rule in RULES:
                groups, row = windows(games, rule, clock)
                stats[arm][rule] = row
                if scenario == "main":
                    for i, group in enumerate(groups):
                        for x in group:
                            detailed.append(dict(arm=arm, rule=rule, session=i, **x))
        summary["clock_scenarios"][scenario] = stats
    save_csv(folder / "sessions.csv", detailed)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    for a, r in summary["arms"].items():
        print(a, r["hits"], r["avg"], r["best"], r["ge90"],
              summary["clock_scenarios"]["main"][a]["gate"])


if __name__ == "__main__":
    assert __debug__
    report(Path(sys.argv[1]))

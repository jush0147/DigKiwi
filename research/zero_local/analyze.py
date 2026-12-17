"""Replay all games, audit branch contracts and summarize paired observations."""
import argparse
import csv
import gzip
import itertools
import json
import math
import random
import statistics as stat
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARMS = "ABC"


def load(folder, index, arm, probe=False):
    suffix = "-probe" if probe else ""
    with gzip.open(folder / f"{index}-{arm}{suffix}.jsonl.gz", "rt") as stream:
        return list(map(json.loads, stream))


def save(folder, name, rows):
    with (folder / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def single_count(t, arm):
    p = t["profile"]
    continuing = arm=="R" and not t["terminal"]
    assert t["plan"] == (t["remaining"] if arm == "A" else 32 if continuing else t["g"])
    assert t["terminal"] == (t["remaining"] == t["g"])
    assert p["exact"] == p["wide"] == (arm == "C" or t["terminal"])
    stages = [s[0] for s in p["stages"]]
    assert ("ds_known" in stages) == p["exact"]
    if "follow" in stages:
        assert continuing and t["route"]["used"] and not t["nodes"] and p["skip"] is None
    else:
        assert not (arm in ("B","R") and not t["terminal"] and p["skip"] is not False)
    if continuing:
        assert not p["goal"] and all(s[3][3]==0 for s in p["stages"])
    assert sum(s[2] for s in p["stages"]) == t["nodes"]
    if arm != "A" and not continuing:
        assert all(s[3][3:] == [0, 0] for s in p["stages"])
    return dict(locks=1, search_us=sum(s[1] for s in p["stages"]), nodes=t["nodes"],
                linear=sum(s[3][0]+s[3][2] for s in p["stages"]),
                mlp=sum(s[3][1]+s[3][2] for s in p["stages"]),
                refills_simulated=sum(s[3][4] for s in p["stages"]),
                global_feature_calls=sum(s[3][3] for s in p["stages"]),
                exact=int(p["exact"]), wide=int(p["wide"]), pimc=int("pimc" in stages),
                beam_goal=int(p["goal"] is True), gate_skip=int(p["skip"] is True),
                ds_worlds=int("ds_worlds" in stages))


def count(t, arm):
    report = Counter(single_count(t, arm))
    post = t.get("after_hold")
    report.update(searches=1, reveal_calls=0, reveal_us=0, reveal_changed_path=0)
    if post is not None:
        extra = single_count({**t, **post},arm)
        extra.pop("locks")
        report.update(extra)
        report.update(searches=1, reveal_calls=1, reveal_us=extra["search_us"],
                      reveal_changed_path=int(post["prior_path"] != t["proposal"]))
    return report


def interval(values):
    rng = random.Random(100913)
    draws = sorted(stat.mean(rng.choices(values,k=len(values))) for _ in range(10000))
    return [draws[249], draws[9749]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("--control", action="store_true", help="both local policies use original lock timing")
    args = parser.parse_args()
    folder = ROOT / ("raw" if args.control else "react")
    outdir = ROOT / "control" if args.control else ROOT
    outdir.mkdir(exist_ok=True)
    games, matches, milestones = [], [], []
    per_g, stages, branches = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    # A separate uninstrumented build of the parent decision engine.
    with gzip.open(ROOT / "reference-f603261.jsonl.gz", "rt") as stream:
        baseline = list(map(json.loads, stream))
    instrumented = load(folder, 0, "A")
    assert len(baseline) == len(instrumented)
    for original, measured in zip(baseline[1:-1], instrumented[1:-1]):
        for key in ("turn","rows","deadline","cur","hold","q","g","remaining","draws","mask","spawned","nodes","path"):
            assert original[key] == measured[key]
    for key in ("status","pieces","cleared"):
        assert baseline[-1][key] == instrumented[-1][key]
    for index in range(8):
        reference_seed = load(folder, index, "A")[0]["args"][0]
        for arm in ARMS:
            data = load(folder, index, arm)
            assert data[0]["args"][0] == reference_seed
            payload = {"game": data}
            side = {}
            if arm == "A":
                for other in "BC":
                    other_data = load(folder, index, other, True)
                    assert other_data[-1]["status"] == data[-1]["status"]
                    payload[other] = other_data
                    side[other] = {r["turn"]: r for r in other_data[1:-1]}
            proc = subprocess.run([args.binary.resolve(),"audit"], input=json.dumps(payload).encode(),
                                  stdout=subprocess.PIPE, check=True)
            replay = list(map(json.loads, proc.stdout.splitlines()))
            assert len(replay) == len(data)-2
            end = data[-1]
            total = Counter()
            thresholds = iter([25,50,75,100])
            at = next(thresholds)
            for t,out in zip(data[1:-1],replay):
                metrics = count(t,arm)
                metrics.update(physical_dig=out["dig"],physical_refill=out["refill"],
                               no_dig=int(out["dig"] == 0), skims=out["lines"]-out["dig"],
                               cap_after=out["cap"])
                total.update(metrics)
                per_g[arm,t["g"]].update(metrics)
                branches[arm,int(t["terminal"])].update(metrics)
                for stage,us,n,(lin,res,full,nonlocal_calls,spawned) in (t["profile"]["stages"] + t.get("after_hold",{}).get("profile",{}).get("stages",[])):
                    stages[arm,stage].update(calls=1,cpu_us=us,nodes=n,linear=lin+full,mlp=res+full,
                                              nonlocal_calls=nonlocal_calls,spawned=spawned)
                if 100-t["remaining"]+out["dig"] >= at:
                    milestones.append(dict(index=index,arm=arm,cleared=at,locks=t["turn"]+1,cap=out["cap"]))
                    at=next(thresholds,101)
                if "agree" in out:
                    other_counts = {k:count(side[k][t["turn"]],k) for k in "BC"}
                    row=dict(index=index,turn=t["turn"],g=t["g"],terminal=int(t["terminal"]),
                             agree_AB=int(out["agree"][0]),agree_AC=int(out["agree"][1]),agree_BC=int(out["agree"][2]))
                    for j,k in enumerate(ARMS):
                        row[f"us_{k}"] = (metrics if k=="A" else other_counts[k])["search_us"]
                        row[f"dig_{k}"] = out["probe_dig"][j]
                        row[f"cap_{k}"] = out["probe_cap"][j]
                    matches.append(row)
            games.append(dict(index=index,seed=reference_seed,arm=arm,status=end["status"],
                              pieces=end["pieces"],cleared=end["cleared"],cpu_s=end["cpu_us"]/1e6,
                              peak_mib=end["peak_kib"]/1024,**total))
    save(outdir, "games.csv",games)
    save(outdir, "same_state.csv",matches)
    save(outdir, "milestones.csv",milestones)
    for filename,mapping,label in [("visible",per_g,"g"),("stages",stages,"stage"),("branches",branches,"terminal")]:
        save(outdir, f"{filename}.csv",[{"arm":k[0],label:k[1],**v} for k,v in sorted(mapping.items())])
    summary={"arms":{},"paired":{}}
    for arm in ARMS:
        rows=[r for r in games if r["arm"]==arm]
        pcs=sorted(r["pieces"] for r in rows if r["status"]=="finish")
        locks=sum(r["locks"] for r in rows)
        mean=lambda key:stat.mean(r[key] for r in rows)
        summary["arms"][arm]=dict(status=dict(Counter(r["status"] for r in rows)),pcs=pcs,
            avg=stat.mean(pcs) if pcs else None,p10=pcs[math.ceil(.1*len(pcs))-1] if pcs else None,
            hit161=sum(p<=161 for p in pcs),
            left_tail={str(k):sum(p<=k for p in pcs) for k in (161,180,185,190)},cpu_game=mean("cpu_s"),
            search_ms_per_lock=sum(r["search_us"] for r in rows)/locks/1000,
            cpu_ms_per_lock=1000*sum(r["cpu_s"] for r in rows)/locks,
            peak_mib=mean("peak_mib"),max_mib=max(r["peak_mib"] for r in rows),
            nodes_game=mean("nodes"),linear_game=mean("linear"),mlp_game=mean("mlp"),
            games_per_core_hour=3600/mean("cpu_s"),skims=mean("skims"),no_dig=mean("no_dig"))
    for a,b in itertools.combinations(ARMS,2):
        pairs=list(zip([r for r in games if r["arm"]==a],[r for r in games if r["arm"]==b]))
        diffs=[y["pieces"]-x["pieces"] for x,y in pairs if x["status"]==y["status"]=="finish"]
        ratios=[math.log(y["cpu_s"]/x["cpu_s"]) for x,y in pairs]
        summary["paired"][b+"-"+a]=dict(pieces=diffs,mean=stat.mean(diffs) if diffs else None,
            ci=interval(diffs) if diffs else None,wins=sum(d<0 for d in diffs),ties=diffs.count(0),
            losses=sum(d>0 for d in diffs),cpu_ratio=math.exp(stat.mean(ratios)),
            cpu_ratio_ci=list(map(math.exp,interval(ratios))))
    (outdir/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    main()

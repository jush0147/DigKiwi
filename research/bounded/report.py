"""Produce session-level tables and an auditable model/empirical separation."""
from bisect import bisect_right
from collections import Counter
from contextlib import nullcontext
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import mean, median, stdev
import sys
import zipfile

from run import ARMS, SESSIONS, STARTS, GROUPS, PARTICLES, TILT, check_draw, jobs, name
from session import BUDGETS, RULES, LIMIT, TARGET, SETUP, SLOT, replay, duration, guard


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def upper95(hits, count):
    """One-sided Clopper-Pearson upper limit, independent Bernoulli units."""
    if hits == count:
        return 1.
    if not hits:
        return 1-0.05**(1/count)
    lo, hi = 0., 1.
    for _ in range(55):
        p = (lo+hi)/2
        cdf = sum(math.comb(count, i)*p**i*(1-p)**(count-i) for i in range(hits+1))
        if cdf > 0.05:
            lo = p
        else:
            hi = p
    return hi


def percentile(a, q):
    return sorted(a)[max(0, math.ceil(q*len(a))-1)]


def paired(a, b):
    """Resample paired, disjoint five-start blocks for a secondary endpoint."""
    delta = [x-y for x,y in zip(a,b)]
    blocks = [mean(delta[i:i+STARTS]) for i in range(0, len(delta), STARTS)]
    rng = random.Random(264)
    means = [sum(rng.choices(blocks, k=len(blocks)))/len(blocks) for _ in range(10000)]
    return dict(mean=mean(delta), interval=[percentile(means, q) for q in (.025, .975)],
                ahead=sum(v>0 for v in delta), tied=delta.count(0), behind=sum(v<0 for v in delta))


def model_stats(values):
    # Independent *systems* are the units here, never individual descendants.
    n = len(values)
    total = sum(values)
    return dict(mean=mean(values), median=median(values), mcse=stdev(values)/math.sqrt(n),
                minimum=min(values), maximum=max(values), nonzero=sum(x>0 for x in values),
                drop_largest=(total-max(values))/(n-1),
                max_share=max(values)/total if total else None)


def model_session(winners, starts, cap, rule):
    """Condition on reaching each start. Successes can never be bound-stopped.

    Both opportunity times and potential success durations use the ideal
    250 ms clock. The independent winning histories are already weighted.
    """
    total = 0.
    for i, left in enumerate(starts):
        last_chance = (left - SETUP - LIMIT*SLOT)//SLOT
        for winner in winners:
            at = winner["dig_at"]
            if at[-1]*SLOT > left:
                continue
            if rule == "reserve" and i+1 < cap and 14 <= last_chance < at[-1]:
                if guard(last_chance, bisect_right(at, last_chance)):
                    continue
            total += winner["mass"]
    return total


def extra_opportunity(group):
    """Post-hoc lower bound on gain over play, in units of one full-start p.

    The ideal clock lets both policies fit four attempts. On this event
    bound adds a full independent fifth draw and play has no fifth draw.
    Its occurrence depends on the first four games only. On the complement
    bound cannot lose a success. This does not measure p.
    """
    extra = 0
    for j in range(0, len(group), 5):
        chunk = group[j:j+5]
        plain, _, _ = replay(chunk, 180, 5, "play", ideal=True)
        safe, _, _ = replay(chunk, 180, 5, "bound", ideal=True)
        extra += int(len(plain) < 5 and len(safe) == 5 and safe[4] >= LIMIT*SLOT)
    return dict(n=extra, rate=extra/SESSIONS,
                lower95=1-upper95(SESSIONS-extra, SESSIONS))


def load(directory):
    draw = json.loads((directory/"draw.json").read_bytes())
    check_draw(draw)
    assert len(bytes.fromhex(draw["key"])) == 32
    assert draw["sessions"] == SESSIONS and draw["starts"] == STARTS
    assert draw["groups"] == GROUPS and draw["particles"] == PARTICLES and draw["tilt"] == TILT
    hashes = json.loads((directory/"hashes.json").read_bytes())
    blind = {arm: [] for arm in ARMS}
    systems = {arm: [] for arm in ARMS}
    assert len(hashes) == len(ARMS)*(SESSIONS*STARTS+GROUPS)
    for kind, i, seed, arm in jobs(draw["key"]):
        filename = name(kind, i, arm)
        blob = (directory/filename).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == hashes[filename]
        rows = list(map(json.loads, gzip.decompress(blob).splitlines()))
        end = rows[-1]
        if kind == "blind":
            assert end["arm"] == arm and end["seed"] == str(seed)
            assert len(blind[arm]) == i and len(rows) == end["pieces"]+1
            assert (end["status"] == "finish") == (end["cleared"] == TARGET)
            assert end["pieces"] <= LIMIT
            blind[arm].append(rows)
        else:
            assert len(systems[arm]) == i
            assert [r["locks"] for r in rows] == [*range(7,148,7),161]
            assert len(end["winners"]) == end["hits"] <= PARTICLES
            assert math.isclose(sum(w["mass"] for w in end["winners"]), end["p"])
            for w in end["winners"]:
                a = w["dig_at"]
                assert a == sorted(set(a)) and len(a) == 100 and 1 <= a[0] <= a[-1] <= 161
                assert w["mass"] > 0
            systems[arm].append({r["locks"]: r for r in rows})
    return draw, blind, systems


def game_info(game, position):
    end = game[-1]
    times = [duration(r) for r in game[:-1]]
    bound = next((r["turn"] for r in game[:-1] if r["non_o_upper"] < r["remaining"]), None)
    assert end["status"] != "finish" or bound is None
    row = dict(session=position//STARTS, order=position%STARTS, **end,
               bound=bound, cpu_us=sum(r["cpu_us"] for r in game[:-1]),
               overtime_us=sum(t-SLOT for t in times), slow=sum(t>SLOT for t in times))
    for p in (28,56,84,112,140):
        row[f"d{p}"] = TARGET-game[p]["remaining"] if end["pieces"] > p else end["cleared"]
    return row


def summarize(directory, out):
    draw, blind, systems = load(directory)
    out.mkdir(exist_ok=True, parents=True)
    saved = out/"summary.json"
    if saved.exists() and json.loads(saved.read_bytes()).get("draw") != draw:
        raise ValueError("Output directory already belongs to a different study")
    games = []
    summary = dict(draw=draw, blind={}, paired={}, model={}, timed=[])
    counts = {}
    session_rows, system_rows = [], []
    for arm in ARMS:
        group = blind[arm]
        for game, control in zip(group, blind["flux"]):
            fields = ("rows", "cur", "q", "hold", "mask", "draws", "remaining")
            assert all(game[0][k] == control[0][k] for k in fields)
        cohort = [game_info(game,i) for i,game in enumerate(group)]
        games.extend(cohort)
        scores = counts[arm] = [g["cleared"] for g in cohort]
        hits = scores.count(TARGET)
        times = [r["wall_us"] for g in group for r in g[:-1]]
        summary["blind"][arm] = dict(
            status=dict(Counter(g["status"] for g in cohort)),
            upper=upper95(hits,len(group)), locks=len(times), mean=mean(scores),
            sd=stdev(scores), q10=percentile(scores,.1), median=median(scores),
            q90=percentile(scores,.9), q95=percentile(scores,.95), best=max(scores),
            ge90=sum(v>=90 for v in scores), ge95=sum(v>=95 for v in scores),
            mean_cpu_s=mean(g["cpu_us"] for g in cohort)/1e6,
            p99_ms=percentile(times,.99)/1000, max_ms=max(times)/1000,
            over_slots=sum(g["slow"] for g in cohort),
            overtime_s=sum(g["overtime_us"] for g in cohort)/1e6,
            mean_bound=mean(g["bound"] if g["bound"] is not None else g["pieces"]
                            for g in cohort),
            extra_opportunity=extra_opportunity(group),
            survivors={},
            checkpoint={p:mean(g[f"d{p}"]*10>=6*p for g in cohort) for p in (28,56,84)})
        # Post-hoc selection diagnostic. Endpoints use all subsequent inputs,
        # including ones that would not be played under the stopping policy.
        for p in (112,126,140):
            kept = [g["cleared"] for g in cohort if g["pieces"] > p
                    and (g["bound"] is None or g["bound"] > p)]
            summary["blind"][arm]["survivors"][p] = dict(
                n=len(kept), mean=mean(kept) if kept else None,
                ge90=sum(v >= 90 for v in kept))
        samples = systems[arm]
        success_mass = [rep[LIMIT]["p"] for rep in samples]
        stats = summary["model"][arm] = model_stats(success_mass)
        stats["cpu_s"] = sum(rep[LIMIT]["cpu_us"] for rep in samples)/1e6
        stats["checkpoint"] = {p:model_stats([rep[p]["check"] for rep in samples])
                               for p in (28,56,84)}
        stats["families147"] = median(rep[147]["families"] for rep in samples)
        stats["mean_ess"] = mean(r["ess"] for rep in samples for t,r in rep.items() if t<LIMIT)
        stats["tail"] = {k:model_stats([rep[LIMIT]["tail"][k-90] for rep in samples])
                         for k in (90,95,100)}
        for i, rep in enumerate(samples):
            end = rep[LIMIT]
            system_rows.append(dict(arm=arm, replicate=i, p=end["p"], hits=end["hits"],
                                    families147=rep[147]["families"],
                                    winning_families=len({w["family"] for w in end["winners"]}),
                                    cpu_us=end["cpu_us"], **{f"p{t}":rep[t]["check"] for t in (28,56,84)}))
        for seconds, cap in BUDGETS:
            # Same independent systems across clocks, to retain covariance.
            per_rule = {}
            for rule in RULES:
                modeled = [0.]*GROUPS
                sacrificed = [0.]*GROUPS
                subset = []
                abandoned = []
                for index in range(SESSIONS):
                    part = group[index*STARTS:(index+1)*STARTS]
                    starts, ends, left = replay(part, seconds, cap, rule)
                    ideal, ideal_ends, _ = replay(part, seconds, cap, rule, ideal=True)
                    abandoned.extend(g[-1]["cleared"] for g,status in zip(part,ends)
                                     if status == "reserve")
                    for i, rep in enumerate(samples):
                        paths = rep[LIMIT]["winners"]
                        kept = model_session(paths,ideal,cap,rule)
                        modeled[i] += kept/SESSIONS
                        # Use the same start times, remove only the voluntary gate.
                        sacrificed[i] += (model_session(paths,ideal,cap,"bound")-kept)/SESSIONS
                    row = dict(arm=arm, seconds=seconds, cap=cap, rule=rule, session=index,
                               starts=len(starts), used_s=seconds-left/1e6, bound=ends.count("bound"),
                               full_slots=sum(t >= LIMIT*SLOT for t in starts),
                               reserve=ends.count("reserve"), win=int("finish" in ends),
                               ideal_starts=len(ideal),
                               ideal_full_slots=sum(t >= LIMIT*SLOT for t in ideal),
                               ideal_win=int("finish" in ideal_ends),
                               stop_reasons=" ".join(ends))
                    session_rows.append(row)
                    subset.append(row)
                per_rule[rule] = modeled
                if seconds == 180:
                    for record, value in zip(system_rows[-GROUPS:], modeled):
                        assert record["arm"] == arm
                        record["session180_"+rule] = value
                wins = sum(x["win"] for x in subset)
                summary["timed"].append(dict(
                    arm=arm, seconds=seconds, cap=cap, rule=rule,
                    wins=wins, upper=upper95(wins,SESSIONS),
                    starts=sum(x["starts"] for x in subset),
                    bound=sum(x["bound"] for x in subset), reserve=sum(x["reserve"] for x in subset),
                    used_s=mean(x["used_s"] for x in subset),
                    full_slots=sum(x["full_slots"] for x in subset),
                    reserve_mean=mean(abandoned) if abandoned else None,
                    reserve_best=max(abandoned, default=None),
                    reserve_wins=abandoned.count(TARGET),
                    ideal_starts=sum(x["ideal_starts"] for x in subset),
                    ideal_wins=sum(x["ideal_win"] for x in subset),
                    ideal_full_slots=sum(x["ideal_full_slots"] for x in subset),
                    model_sacrifice=model_stats(sacrificed),
                    model_ideal=model_stats(modeled)))
            diff = [a-b for a,b in zip(per_rule["reserve"],per_rule["bound"])]
            summary.setdefault("reserve_minus_bound_ideal", {}).setdefault(arm,{})[seconds] = dict(
                mean=mean(diff), mcse=stdev(diff)/math.sqrt(GROUPS),
                positive=sum(x>0 for x in diff), negative=sum(x<0 for x in diff))
    for arm in ("kite", "tilt"):
        summary["paired"][arm+"-flux"] = paired(counts[arm], counts["flux"])
    summary["paired"]["tilt-kite"] = paired(counts["tilt"], counts["kite"])
    write_csv(out/"games.csv",games)
    write_csv(out/"sessions.csv",session_rows)
    write_csv(out/"systems.csv",system_rows)
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    for item in summary["timed"]:
        if item["seconds"]==180:
            print(item["arm"],item["rule"],item["wins"],item["starts"],item["model_ideal"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    path, out = map(Path,sys.argv[1:])
    with (nullcontext(path) if path.is_dir() else zipfile.ZipFile(path)) as src:
        summarize(path if path.is_dir() else zipfile.Path(src),out)

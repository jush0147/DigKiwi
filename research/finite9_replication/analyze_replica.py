"""Analysis of the fixed landing policy. All grouping by outcome is offline."""
import json
from collections import Counter
from statistics import mean

from collect_replica import DATA, PREVIOUS, collect, event, ex, pairs, sys
from analyze_duel import stats
from forks import trajectory_queue

TASKS = ("fresh9", "cap9")


def paired_report(base, games):
    assert [g["seed"] for g in base] == [g["seed"] for g in games]
    delta = [ex.objective(y) - ex.objective(x) for x, y in zip(base, games, strict=True)]
    split = [[v for v, g in zip(delta, base, strict=True) if g["task"] == t] for t in TASKS]
    assert len(split[0]) == len(split[1])
    return dict(mean=mean(delta), ci=ex.intervals(split), hist=dict(Counter(delta)),
                by_task={t: dict(mean=mean(ds), hist=dict(Counter(ds)))
                         for t, ds in zip(TASKS, split, strict=True)},
                wins=sum(d < 0 for d in delta), ties=delta.count(0), losses=sum(d > 0 for d in delta),
                saved=-sum(min(0, d) for d in delta), lost=sum(max(0, d) for d in delta))


def timing(games):
    result = stats(games)
    locks = sum(len(g["turns"]) for g in games)
    result.update(locks=locks, cpu_per_game=result["cpu"]/len(games),
                  ms_per_lock=result["cpu"]*1000/locks)
    return result


def compare(rows, points):
    base, alt = rows[::2], rows[1::2]
    result = dict(base=timing(base), always=timing(alt))
    result["always"].update(accepted=len(points), paired=paired_report(base, alt))
    result["advance"] = (result["always"]["paired"]["ci"][1] < 0 and
                         result["always"]["left"][13] >= result["base"]["left"][13])
    for name, file in (("small","weights.json"), ("expanded","expanded.json")):
        weights = json.loads((PREVIOUS/file).read_text())
        chosen = base.copy()
        take = 0
        for i, r in points:
            score = sum(w*f for w, f in zip(weights, r["diff"], strict=True))
            r[name] = score
            if score < 0:
                chosen[i] = alt[i]
                take += 1
        s = stats(chosen)
        for key in ("cpu","nodes","peak_kib"):
            del s[key]
        s.update(accepted=take, paired=paired_report(base,chosen), vs_always=paired_report(alt,chosen))
        result[name] = s
    return result


def diagnostics(rows, points, repeats):
    for j,(i,r) in enumerate(points):
        x,y = rows[2*i:2*i+2]
        l = r["lock"]
        t = x["turns"][l-1]
        r["used_hold"] = "Hold" in t["inputs"]
        before = t["before"]
        q = before["current_and_next_five"]
        r["piece"] = (before["hold"] or q[1]) if r["used_hold"] else q[0]
        r["dug"] = [g["turns"][l-1]["dug"] for g in (x,y)]
        if x["finish"] == y["finish"] == "finished":
            def ordinary(g):
                return sum(u["lines"]-u["dug"] for u in g["turns"])
            r["skim_delta"] = ordinary(y) - ordinary(x)
            r["exit_delta"] = (y["turns"][-1]["ordinary_cells_after"]
                               - x["turns"][-1]["ordinary_cells_after"])
            assert 4*r["delta"][0] == 10*r["skim_delta"] + r["exit_delta"]
        if j < 8:
            group = repeats[6*j:6*j+6]
            draws = {tuple(sorted(trajectory_queue(g["turns"]).items())) for g in group[::2]}
            r["distinct_streams"] = len(draws)
            r["repeats"] = [ex.objective(b)-ex.objective(a) for a,b in pairs(group)]
            assert len(r["repeats"]) == 3
    ret = [r for _,r in points]
    repeats_per_gate = {}
    for key in ("always","small","expanded"):
        effects = [mean(r["repeats"]) if key=="always" or r[key]<0 else 0 for r in ret[:8]]
        repeats_per_gate[key] = dict(effects=effects, avg=mean(effects))
    return dict(events=ret, repeat_by_gate=repeats_per_gate, eligible_by_task=dict(Counter(r["task"] for r in ret)),
                changed_by_visible=dict(Counter(r["visible"] for r in ret)),
                initial=[r["delta"][0] for r in ret[:8]],
                repeated=[mean(r["repeats"]) for r in ret[:8]])


def historical(rows):
    previous = ex.load(PREVIOUS/"valid.jsonl.gz")
    old = ex.load(PREVIOUS/"train.jsonl.gz") + ex.load(PREVIOUS/"more.jsonl.gz")
    assert not {g["seed"] for g in rows} & {g["seed"] for g in previous+old}
    assert len({g["seed"] for g in previous+rows}) == 104
    combined = previous+rows
    points = [(i,r) for i,(x,y) in enumerate(pairs(combined)) if (r:=event(x,y))]
    result = compare(combined,points)
    del result["advance"]  # descriptive only, the gate applies to the new batch
    return result


def main(mode):
    rows, points, repeats = collect("audit")
    result = compare(rows, points)
    result["diagnostics"] = diagnostics(rows,points,repeats)
    result["both_validation_batches"] = historical(rows)
    file = DATA/"results.json"
    if mode == "audit":
        assert json.loads(file.read_text()) == json.loads(json.dumps(result))
    else:
        ex.save(file,result)
    for k in ("base","always","small","expanded","both_validation_batches"):
        print(k,result[k])
    for r in result["diagnostics"]["events"]:
        print(r["seed"],r["piece"],r["lock"],r["delta"],r.get("repeats"),r.get("skim_delta"))


if __name__ == "__main__":
    main(sys.argv[1])

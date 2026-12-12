"""Model coverage and paired-run accounting on the archived games."""
from statistics import median
import json
from mine import DATA, ex


def coverage():
    h = json.loads((DATA/"head.json").read_text())
    pairs = json.loads((DATA/"training.json").read_text())
    scores = {s:sum(v*w for v,w in zip(p["delta_features"],h["weights"]+h["future_weights"],strict=True))
              for s,p in pairs.items()}
    games = ex.load(DATA/"games.jsonl.gz")
    result = {"positive":[s for s,p in pairs.items() if p["positive"]],
              "training_switches":[s for s,x in scores.items() if x < -h["intervention_margin"]]}
    for arm in ("base","trained"):
        group = [r for r in games if r["arm"]==arm]
        turns = [t for r in group for t in r["turns"]]
        assert all(not t["added"] for t in turns)
        calls = [p for t in turns for p in t["performance"]["searches"]]
        assert all(not p["branches"]["dedicated_endgame"] and not p["branches"]["wide_endgame"]
                   and p["branches"]["beam_width"]==80 for p in calls)
        decisions = [t["rerank"] for t in turns if t.get("rerank")]
        for d in decisions:
            scores = d["predicted_deltas"]
            assert d["chosen_rank"] == (scores.index(min(scores)) if min(scores)<-h["intervention_margin"] else 0)
        assert arm=="trained" or not decisions
        result[arm]=dict(locks=len(turns),eligible=len(decisions),switches=sum(d["chosen_rank"]>0 for d in decisions),
                         nodes=sum(t["nodes"] for t in turns),rss_kib=median(g["peak_rss_kib"] for g in group),
                         cpu_seconds=sum(g["cpu_ticks"] for g in group)/100,
                         mlp=sum(p["mlp_evals"] for c in calls for p in c["phases"]))
    return result


if __name__=="__main__":
    print(json.dumps(coverage(),indent=2))

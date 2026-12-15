"""Audit the common exogenous streams and score paired full games."""
import csv
import gzip
import json
import math
import random
import statistics as st

from run import ROOT, SEEDS


def read(i, arm):
    with gzip.open(ROOT / "raw" / f"{i:02}-{arm}.jsonl.gz") as f:
        header, *moves, end = map(json.loads, f)
    assert header == dict(audit=False, cache="on", limit=None, panel="margin",
                          policy="bc4-h10-b36-m-v1", seed=str(SEEDS[i]), source="uniform")
    assert end["pieces"] == len(moves)
    assert end["status"] in {"finish", "censored", "unknown", "topout"}
    assert (end["cleared"] == 100) == (end["status"] == "finish")
    pieces, holes = [], []
    for t, m in enumerate(moves):
        assert m["turn"] == t and len(m["q"]) == 5
        add = m["draws"] - len(pieces)
        assert add == (6 if not t else 1 + int(prev["hold"] is None and prev["selected"][4]))
        pieces.extend(([m["cur"]] + m["q"])[-add:])
        assert pieces[-6:] == [m["cur"]] + m["q"]
        n = m["spawned"] - len(holes)
        assert 0 <= n <= m["g"]
        holes.extend(reversed(m["rows"][:n]))
        assert list(reversed(holes[-m["g"]:])) == m["rows"][:m["g"]]
        assert m["remaining"] == 100 - len(holes) + m["g"]
        prev = m
    for j in range(0, len(pieces), 7):
        bag = pieces[j:j+7]
        assert len(set(bag)) == len(bag) and set(bag) <= set("IOTSZJL")
    assert all(h.bit_count() == 9 for h in holes)
    if end["status"] == "finish":
        assert len(holes) == 100 and prev["remaining"] == 1
    # Record the state after 161 locks. If a game ended earlier, keep its final score.
    end["dug161"] = 100 - moves[161]["remaining"] if len(moves) > 161 else end["cleared"]
    return end, pieces, holes


def pair(i):
    a, b = [read(i, arm) for arm in ("bc4", "fit")]
    for x, y in zip(a[1:], b[1:]):
        n = min(len(x), len(y))
        assert x[:n] == y[:n]
    row = dict(index=i, seed=SEEDS[i])
    for arm, (end, _, _) in zip(("bc4", "fit"), (a, b)):
        row.update({arm + "_" + k: end[k] for k in ("status","pieces","cleared","dug161","cpu_us")})
    delta = None
    if a[0]["status"] == b[0]["status"] == "finish":
        delta = b[0]["pieces"] - a[0]["pieces"]
    row["fit_minus_bc4"] = delta
    if delta is not None:
        row["winner"] = "fit" if delta < 0 else "bc4" if delta > 0 else "tie"
    elif a[0]["status"] == "finish":
        row["winner"] = "bc4"
    elif b[0]["status"] == "finish":
        row["winner"] = "fit"
    else:
        row["winner"] = "both_dnf"
    return row


def summary(rows):
    out = {"overall": {label: sum(r["winner"] == label for r in rows)
                       for label in ["bc4", "fit", "tie", "both_dnf"]}}
    for arm in ("bc4", "fit"):
        counts = [r[arm + "_pieces"] for r in rows if r[arm + "_status"] == "finish"]
        cleared = [r[arm+"_cleared"] for r in rows]
        out[arm] = dict(finished=len(counts), mean_cleared=st.mean(cleared),
                        median_cleared=st.median(cleared),
                        mean_dug161=st.mean(r[arm+"_dug161"] for r in rows),
                        topout=sum(r[arm+"_status"]=="topout" for r in rows),
                        censored=sum(r[arm+"_status"]=="censored" for r in rows),
                        mean_cpu_s=st.mean(r[arm + "_cpu_us"] for r in rows)/1e6,
                        at_most={n:sum(x<=n for x in counts) for n in [161,175,180,185,190,200]})
        if counts:
            out[arm].update(mean=st.mean(counts), median=st.median(counts),
                        best=min(counts), worst=max(counts), sd=st.pstdev(counts))
    d = [r["fit_minus_bc4"] for r in rows if r["fit_minus_bc4"] is not None]
    lead = [r["bc4_dug161"] - r["fit_dug161"] for r in rows]
    rng = random.Random(161)
    boot = sorted(sum(rng.choices(lead,k=len(lead)))/len(lead) for _ in range(50000))
    out["bc4_lead_at_161"] = dict(mean=st.mean(lead), min=min(lead), max=max(lead),
                                  bootstrap95=[boot[1250],boot[48749]])
    if not d:
        out["fit_minus_bc4"] = None
        return out
    rng = random.Random(771)
    boot = sorted(sum(rng.choices(d,k=len(d)))/len(d) for _ in range(50000))
    wins, losses = sum(x<0 for x in d), sum(x>0 for x in d)
    n = wins + losses
    p = min(1, 2 * sum(math.comb(n,k) for k in range(min(wins,losses)+1)) / 2**n)
    out["fit_minus_bc4"] = dict(mean=st.mean(d), median=st.median(d), min=min(d), max=max(d),
                                wins=wins, ties=d.count(0), losses=losses,
                                bootstrap95=[boot[1250],boot[48749]], sign_p=p)
    return out


if __name__ == "__main__":
    assert [int(s) for s in (ROOT/"seeds.txt").read_text().split()] == SEEDS
    rows = [pair(i) for i in range(32)]
    with (ROOT/"results.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    result = json.dumps(summary(rows),indent=2)
    print(result)
    (ROOT/"summary.json").write_text(result+"\n")

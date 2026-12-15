"""Post-process a screen or final panel. Requires NumPy and SciPy. Never runs a search."""

import csv
import gzip
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import beta, binomtest

from collect import check, quant, summary
from frozen import HASHES, MODELS, N_SHARDS, RUNNER, hit, promote, utility

N_BOOT = 20000
RNG_SEED = 7945702


def read_panel(path):
    assert __debug__
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as f:
        rows = [json.loads(line) for line in f]
    manifest = json.loads((path.parent / "manifest.json").read_text())
    assert manifest["runner"] == RUNNER and manifest["models"] == HASHES
    assert all(r["binary"] == manifest["executables"][r["model"]] for r in rows)
    screen = [r for r in rows if r["cohort"] == "screen"]
    other = [r for r in rows if r["cohort"] == "confirm"]
    assert len(rows) == len(screen) + len(other)
    check(screen, "screen", MODELS)
    chosen = promote(screen)
    panels = [("screen", screen, MODELS)]
    if other:
        check(other, "confirm", chosen)
        panels.extend([("confirm", other, chosen), ("pooled", rows, chosen)])
    return panels


def exact(k, n):
    # Clopper-Pearson. The last field is a separate one-sided upper bound.
    return {
        "lo95": beta.ppf(0.025, k, n - k + 1) if k else 0.0,
        "hi95": beta.ppf(0.975, k + 1, n - k) if k < n else 1.0,
        "upper95": beta.ppf(0.95, k + 1, n - k) if k < n else 1.0,
    }


def describe(label, rows):
    m = rows[0]["model"]
    n = len(rows)
    key = {"panel": label, "model": m, "n": n}
    h = sum(r["full_us"] for r in rows) / 3.6e9
    c = sum(r["cap_us"] for r in rows) / 3.6e9
    s = dict(panel=label, **summary(rows))
    s.update(
        points=sum(map(utility, rows)),
        full_runs_h=n / h,
        cpu_saved=1 - c / h,
        early_finishes=sum(r["cap_status"] == "finish" for r in rows),
        topouts=sum(r["full_status"] == "topout" for r in rows),
        censored=sum(r["full_status"] == "censored" for r in rows),
        best_indices=" ".join(
            str(r["index"]) for r in rows if r["pieces"] == s["best"]
        ),
    )
    exc = [r for r in rows if r["cap_status"] == "excluded"]
    for col, subset in (("locks", exc), ("dug", exc), ("at161", rows)):
        values = [r[col] for r in subset]
        for p in [5, 50, 95, 100]:
            s[f"{col}_p{p}"] = quant(values, p / 100) if values else None
    for k in (100, 110, 120, 130, 140, 150, 155, 160, 161):
        s[f"reached_{k}"] = sum(r["locks"] >= k for r in rows)
    thresholds = []
    for k in range(161, 191):
        count = sum(hit(r, k) for r in rows)
        assert k != 161 or count == s["early_finishes"]
        mode, t = ("161", c) if k == 161 else ("full", h)
        ci = exact(count, n)
        thresholds.append(
            dict(
                **key,
                le=k,
                hits=count,
                rate=count / n,
                **ci,
                mode=mode,
                cpu_h=t,
                hits_h=count / t,
                upper95_at_measured_speed=ci["upper95"] * n / t,
                cpu_h_per_hit=t / count if count else None,
            )
        )
    assert sum(t["hits"] for t in thresholds[:20]) == s["points"]
    return s, thresholds


def paired(label, a, b):
    """Compare challenger b to original a at the same seed."""
    assert [r["index"] for r in b] == [r["index"] for r in a]
    for k in range(161, 191):
        x = np.array([hit(r, k) for r in a])
        y = np.array([hit(r, k) for r in b])
        wins = int(sum(y & ~x))
        losses = int(sum(x & ~y))
        yield {
            "panel": label,
            "model": b[0]["model"],
            "n": len(a),
            "le": k,
            "both": int(sum(x & y)),
            "challenger_only": wins,
            "BC4_only": losses,
            "neither": int(sum(~(x | y))),
            "diff_pp": 100 * (wins - losses) / len(a),
            "mcnemar_p": binomtest(wins, wins + losses).pvalue
            if wins + losses
            else 1.0,
        }


def overlap(label, groups):
    """Describe redundancy. Do not use these post hoc metrics to select models."""
    for a, b in combinations(groups, 2):
        pairs = list(zip(groups[a], groups[b], strict=True))
        assert all(x["index"] == y["index"] for x, y in pairs)
        rec = {
            "panel": label,
            "first": a,
            "second": b,
            "n": len(pairs),
            "same_path": sum(x["path_sha256"] == y["path_sha256"] for x, y in pairs),
            "same_result": sum(
                (x["full_status"], x["pieces"]) == (y["full_status"], y["pieces"])
                for x, y in pairs
            ),
            "same_stop": sum(
                (x["cap_status"], x["locks"], x["dug"])
                == (y["cap_status"], y["locks"], y["dug"])
                for x, y in pairs
            ),
        }
        for k in [161, 167, 170, 175, 180]:
            rec[f"both{k}"] = sum(hit(x, k) and hit(y, k) for x, y in pairs)
            rec[f"first_only{k}"] = sum(hit(x, k) and not hit(y, k) for x, y in pairs)
            rec[f"second_only{k}"] = sum(hit(y, k) and not hit(x, k) for x, y in pairs)
        yield rec


def bootstrap(label, groups):
    """Resample whole VMs with replacement inside each stage, keeping all seed pairs."""
    rng = np.random.default_rng(RNG_SEED)
    names = list(groups)
    assert names[0] == "BC4"
    features = ["tail_points_h", "hit175_h", "rate175_pp", "cap_runs_h"]
    # First draw is the original panel, followed by N_BOOT bootstrap replicates.
    totals = np.zeros((1 + N_BOOT, len(names), 5))
    for stage, n in N_SHARDS.items():
        if label not in (stage, "pooled"):
            continue
        block = np.zeros((n, len(names), 5))
        for j, m in enumerate(names):
            for r in groups[m]:
                if r["cohort"] == stage:
                    block[r["slot"], j] += (
                        utility(r),
                        int(hit(r, 175)),
                        1,
                        r["full_us"],
                        r["cap_us"],
                    )
        assert np.all(block[:, :, 2] == block[:, :1, 2]) and np.all(block[:, :, 2] > 0)
        draws = rng.multinomial(n, [1 / n] * n, size=N_BOOT)
        totals[0] += block.sum(axis=0)
        totals[1:] += (draws @ block.reshape(n, -1)).reshape(N_BOOT, len(names), 5)
    score, hits, count, full, cap = np.moveaxis(totals, 2, 0)
    for metric, arr in zip(
        features,
        [
            score * 3.6e9 / full,
            hits * 3.6e9 / full,
            100 * hits / count,
            count * 3.6e9 / cap,
        ],
        strict=True,
    ):
        for j, m in enumerate(names[1:], 1):
            diff = arr[:, j] - arr[:, 0]
            alpha = 0.025 / (len(names) - 1)
            lo, hi, lo_adj, hi_adj = np.quantile(
                diff[1:], [0.025, 0.975, alpha, 1 - alpha]
            )
            yield {
                "panel": label,
                "model": m,
                "metric": metric,
                "BC4": arr[0, 0],
                "challenger": arr[0, j],
                "delta": diff[0],
                "lo95": lo,
                "hi95": hi,
                "bonf_lo": lo_adj,
                "bonf_hi": hi_adj,
            }


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: round(float(v), 9) if isinstance(v, (float, np.floating)) else v
                    for k, v in row.items()
                }
            )


def analyze(panels, out):
    out.mkdir(parents=True, exist_ok=True)
    totals, thresholds, pairs, intervals = [], [], [], []
    concordance = []
    for label, rows, names in panels:
        groups = {
            m: sorted((r for r in rows if r["model"] == m), key=lambda r: r["index"])
            for m in names
        }
        for m, group in groups.items():
            s, t = describe(label, group)
            totals.append(s)
            thresholds.extend(t)
            if m != "BC4":
                pairs.extend(paired(label, groups["BC4"], group))
        concordance.extend(overlap(label, groups))
        intervals.extend(bootstrap(label, groups))
    for name, records in (
        ("metrics", totals),
        ("thresholds", thresholds),
        ("paired", pairs),
        ("overlap", concordance),
        ("bootstrap", intervals),
    ):
        write(out / (name + ".csv"), records)


if __name__ == "__main__":
    analyze(read_panel(Path(sys.argv[1])), Path(sys.argv[2]))

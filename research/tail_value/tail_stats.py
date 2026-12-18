"""Paired whole-opening uncertainty. No weighting or selection on achieved progress."""
import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import binomtest

from draw import SIZES

REPS = 10000


def parts(x):
    """Decile means and survival counts as fractions, along the last axis."""
    x = np.asarray(x)
    n = x.shape[-1]
    assert n >= 10 and n % 10 == 0
    k = n // 10
    a = np.sort(x, axis=-1)
    bottom = a[..., :k].mean(-1)
    center = a[..., k:-k].mean(-1)
    top = a[..., -k:].mean(-1)
    return dict(mean=x.mean(-1), bottom=bottom, center=center, top=top,
                gap=top-center, p90=(x >= 90).mean(-1),
                excess90=np.maximum(x-90, 0).mean(-1))


def metrics(x, y):
    """Candidate minus reference. Compare with translating the reference by delta."""
    a, b = parts(x), parts(y)
    d = {k: a[k]-b[k] for k in a}
    cut = 90 - d["center"]
    lo = np.floor(cut)
    mix = cut-lo
    p_shift = (1-mix)*(y >= lo[..., None]).mean(-1) + mix*(y >= lo[..., None]+1).mean(-1)
    return dict(**d, shift_gain=p_shift-b["p90"], beyond_shift=a["p90"]-p_shift)


def paired_hit(a, b):
    x, y = np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)
    assert x.shape == y.shape
    p, q = int((x & ~y).sum()), int((~x & y).sum())
    return dict(candidate=int(x.sum()), reference=int(y.sum()),
                only_candidate=p, only_reference=q, both=int((x & y).sum()),
                neither=int((~x & ~y).sum()), difference=float(x.mean()-y.mean()),
                relative=float(x.sum()/y.sum()-1) if y.any() else None,
                exact_p=float(binomtest(p, p+q).pvalue) if p+q else 1.)


def interval(value, data):
    q = np.quantile(data, [.0125, .025, .975, .9875]).tolist()
    return dict(value=float(value), ci95=q[1:3], ci975=[q[0], q[3]])


def contrast(x, y):
    x, y = np.asarray(x), np.asarray(y)
    assert x.shape == y.shape
    d = metrics(x, y)
    rng = np.random.default_rng(6401)
    draws = {k: [] for k in d}
    rr = []
    for _ in range(REPS // 250):
        idx = rng.integers(len(x), size=(250, len(x)))
        a, b = x[idx], y[idx]
        for k, values in metrics(a, b).items():
            draws[k].extend(values)
        p, q = (a >= 90).sum(-1), (b >= 90).sum(-1)
        rr.extend(p[q>0]/q[q>0]-1)
    stats = {k: interval(v, draws[k]) for k, v in d.items()}
    hit = paired_hit(x >= 90, y >= 90)
    if len(rr) == REPS:
        stats["relative90"] = interval(hit["relative"], rr)
    return dict(n=len(x), candidate=parts(x), reference=parts(y),
                threshold90=hit, delta=stats, relative_undefined_draws=REPS-len(rr))


def series(rows, arm):
    chosen = sorted((r for r in rows if r["arm"] == arm), key=lambda r: int(r["i"]))
    assert [int(r["i"]) for r in chosen] == list(range(len(chosen)))
    return chosen


def compare(rows, arm, ref, n):
    x, y = series(rows, arm)[:n], series(rows, ref)[:n]
    assert len(x) == len(y) == n
    assert [r["seed"] for r in x] == [r["seed"] for r in y]
    result = contrast([int(r["digs"]) for r in x], [int(r["digs"]) for r in y])
    if "finish175" in x[0]:
        result["finish175"] = paired_hit([int(r["finish175"]) for r in x],
                                        [int(r["finish175"]) for r in y])
    return result


def report(folder):
    old = Path(__file__).resolve().parents[1] / "cpu_slack/results/paired.csv"
    with old.open() as f:
        historical = list(csv.DictReader(f))
    with (folder / "paired.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert not {r["seed"] for r in historical} & {r["seed"] for r in rows}
    size = [("kite",480), ("wide",480), ("flux",240), ("kite",240), ("wide",240),
            ("crest",240)] + [(a,120) for a in SIZES]
    stats = {}
    for arm, n in size:
        r = series(rows, arm)[:n]
        d = np.array([int(t["digs"]) for t in r])
        assert len(d) == n
        stats[f"{arm}-{n}"] = dict(n=n, **parts(d), worst=int(d.min()), best=int(d.max()),
            at_least={str(k):int((d >= k).sum()) for k in range(86,101)},
            finish175=sum(int(t["finish175"]) for t in r))
    pairs = [("wide","kite",480), ("wide","flux",240), ("kite","flux",240),
             ("crest","kite",240), ("crest","wide",240), ("wide","kite",120),
             ("span","kite",120), ("span","wide",120), ("mean","kite",120),
             ("lift","kite",120), ("lift","mean",120), ("tilt","kite",120),
             ("crest","tilt",120), ("crest","lift",120), ("surge","wide",120),
             ("surge","crest",120)]
    results = dict(arms=stats, paired={f"{a}-{b}-{n}":compare(rows, a, b, n) for a,b,n in pairs},
                   historical_only={b:compare(historical, "wide", b, 180) for b in ("kite","flux")})
    (folder / "tail.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    assert __debug__
    report(Path(sys.argv[1]))

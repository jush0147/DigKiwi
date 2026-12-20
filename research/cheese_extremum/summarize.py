"""Exact probability for one explicit event, and separate sample statistics."""
import csv
from fractions import Fraction
import json
import math
from pathlib import Path
import sys


def mass(holes):
    prev, product = 0, Fraction(1)
    for x in holes:
        w = 1 if x in "09" else 2
        product *= Fraction(w, 18-prev)
        prev = w
    return product


def event(directory):
    with (directory/"best100.jsonl").open() as f:
        spec = json.loads(next(f))
    # From bag 2 through 16 prescribe 15 complete bags. In bag 17
    # prescribe just the first four draws, then ignore all future draws.
    assert spec["bags"][16][:4] == "ZLJT"
    p = Fraction(1, 5040**15 * (7*6*5*4))
    tail = "967613"+spec["holes"][12:]
    with (directory/"openings.tsv").open() as f:
        prefixes = [r["six_holes"] for r in csv.DictReader(f, delimiter="\t")
                    if r["bag"][:2] not in ("SZ","ZS")]
    assert len(prefixes) == 4800
    holes = sum(mass(h+tail[0]) for h in prefixes)/len(prefixes)
    holes *= mass(tail) / mass(tail[0])
    return {"bags_after_first": str(p), "mean_hole_mass": str(holes),
            "joint": str(p*holes), "decimal": f"{float(p*holes):.10e}"}


def counts(path):
    with path.open() as f:
        a = [list(map(int,r)) for r in csv.reader(f)]
    assert len(a) == 128
    for b,r in enumerate(a,100):
        assert len(r) == 205 and r[:2] == [b,131072] and sum(r[3:]) == r[1]
    _, n, work, *hist = map(sum,zip(*a))
    assert sum(hist[101:]) == 0  # a limit is never a negative
    hist = hist[:101]
    assert hist[100] == 0
    passed = {k: sum(hist[k:]) for k in [1,2,3,4,5,6,7,8,9,10,12,15,18,20,21,22,23,24,100]}
    return dict(n=n, work=work, limited=0, at_least=passed, rate5=passed[5]/n,
                largest=max(k for k,v in enumerate(hist) if v))


def run(directory):
    loose, tight = [counts(directory/f"{name}.csv") for name in ["loose","samples"]]
    assert all(tight["at_least"][k] <= v for k,v in loose["at_least"].items())
    # One-sided Clopper-Pearson endpoint for 0 observed positives.
    p = -math.expm1(math.log(.05)/tight["n"])
    out = dict(explicit_event=event(directory), loose=loose, tightened=tight,
               iid_upper_95_conditional=p, iid_upper_95_unconditional=p*3/7)
    s = json.dumps(out, indent=2)+"\n"
    (directory/"summary.json").write_text(s)
    print(s, end="")


if __name__ == "__main__":
    run(Path(sys.argv[1]))

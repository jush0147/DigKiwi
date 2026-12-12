"""Direct finite-game selection on the ordinary-clear versus stack tradeoff."""
from pathlib import Path
import json
import gzip
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "finite9_value"))
import experiment as e

DATA = HERE / "data"
e.DATA = DATA
e.PLAN = json.loads((HERE / "plan.json").read_text())


def models():
    lines = e.BASE.read_text().splitlines()
    assert e.digest(e.BASE) == e.PLAN["baseline_sha256"]
    means, inv = [list(map(float, lines[i].split())) for i in (1, 2)]
    for arm, k in e.PLAN["fit"]["strengths"].items():
        # Add k * (stack - visible garbage - 10) to the raw BC4 value.
        e.write_model(lines, arm, k, [3, 1], [1/inv[3], -1/inv[1]], means[3]-means[1]-10)


if __name__ == "__main__":
    phase, scratch = sys.argv[1:]
    models()
    chosen = None if phase == "develop" else json.loads((DATA / "chosen.json").read_text())["arm"]
    archive = DATA / (phase + ".jsonl.gz")
    if scratch != "audit":
        out = Path(scratch) / phase
        e.play(phase, out, 4, chosen)
        with gzip.open(archive, "wt") as f:
            for g in e.load(out):
                print(json.dumps(g, separators=(",", ":")), file=f)
    rows = e.load(archive)
    for row in rows:
        a = row["arm"]
        assert row["model_sha256"] == e.digest(e.BASE if a == "base" else DATA / (a+".txt"))
    report = e.summarize(phase, rows, chosen)
    result = e.select(report) if not chosen else e.assess_gate(phase, report, chosen)
    for name, obj in [(phase+"_summary", report), ("chosen" if not chosen else phase+"_gate", result)]:
        path = DATA / (name+".json")
        if scratch == "audit":
            assert json.loads(path.read_text()) == json.loads(json.dumps(obj))
        else:
            e.put(path, obj)
    e.emit(result)

"""Public observation replay, single engine and one outstanding request at a time."""
import json
import math
from pathlib import Path
import statistics as st
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "deploy/evidence"
ARM = ("flux", "kite", "tilt", "wide", "deep", "sail")
OUT = HERE / "calibration"


def events(name):
    return list(map(json.loads, (DATA / (name + ".jsonl")).read_bytes().splitlines()))


def quant(x, p):
    return sorted(x)[math.ceil(p * len(x)) - 1]


def field():
    turns = []
    for r in events("field-100l"):
        t = r["ms"]
        if r["event"] == "start":
            start = t
        if r["event"] == "spawn":
            if turns:
                turns[-1]["keys"].append(t - previous)
                turns[-1]["period"] = t - spawn
            else:
                setup = t - start
            spawn = t
            turns.append(dict(keys=[]))
        if r["event"] == "decision":
            turns[-1]["rpc"] = r["decision_ms"]
        if r["event"] == "suggestion":
            suggest = t
            turns[-1]["wait"] = t - spawn - 500
            previous = None
        if r["event"] == "input":
            if previous is None:
                turns[-1]["scan"] = t - suggest
            else:
                turns[-1]["keys"].append(t - previous)
            previous = t
    assert len(turns) == 195 and "period" not in turns[-1]
    return setup, turns[:-1]


def costs(turns):
    return (st.mean(r["wait"] for r in turns), st.mean(r["scan"] for r in turns),
            st.mean(k for r in turns for k in r["keys"]))


def replay(binary, arm, name):
    data = events(name)
    obs = [e["observation"] for e in data if e["event"] == "request"]
    answers = [e["decision"] for e in data if e["event"] == "decision"]
    assert len(obs) == len(answers) == (159 if name == "flux-2pps" else 195)
    timings = []
    with subprocess.Popen([binary, "--strategy", arm], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for o, expected in zip([obs[0]] + obs, [answers[0]] + answers):
            inp = json.dumps(o).encode() + b"\n"
            t = time.monotonic_ns()
            proc.stdin.write(inp)
            proc.stdin.flush()
            out = proc.stdout.readline()
            timings.append((time.monotonic_ns() - t) / 1e6)
            assert json.loads(out)["action"] == "play"
            if arm == "flux":
                assert json.loads(out) == expected
        proc.stdin.close()
        assert proc.wait() == 0
    return timings[1:]


def summary(data):
    windows = json.loads((DATA / "windows.json").read_bytes())["latency_ms"]
    setup, turns = field()
    wait, scan, key = costs(turns[:97])
    test = turns[97:]
    err = [500 + wait + scan + key * len(r["keys"]) - r["period"] for r in test]
    report = dict(setup_ms=setup, wait_scan_key_ms=costs(turns), holdout_97=dict(
        fit_ms=[wait, scan, key], mae_ms=st.mean(map(abs, err)), total_error_ms=sum(err),
        observed_ms=sum(r["period"] for r in test)), paired={})
    for fixture, arms in data.items():
        for arm, times in arms.items():
            win = (windows[arm]["raw"] if fixture == "flux-2pps" and arm in windows
                   else [e["decision_ms"] for e in events(fixture) if e["event"] == "decision"]
                   if fixture == "field-100l" and arm == "flux" else None)
            stats = dict(linux_ms=[quant(times, q) for q in (.5, .95, .99, 1)])
            if win:
                stats.update(windows_ms=[quant(win, q) for q in (.5, .95, .99, 1)],
                             ratio=sum(win) / sum(times),
                             p95_ratio=quant([w / t for w, t in zip(win, times)], .95))
            report["paired"][fixture + "/" + arm] = stats
    return report


if __name__ == "__main__":
    path = OUT / "linux_ms.json"
    if len(sys.argv) > 1:
        data = {}
        for fixture in ["flux-2pps", "field-100l"]:
            data[fixture] = {}
            for arm in ARM:
                print(fixture, arm, flush=True)
                data[fixture][arm] = replay(sys.argv[1], arm, fixture)
        path.write_text(json.dumps(data, indent=2) + "\n")
    report = summary(json.loads(path.read_bytes()))
    (OUT / "fit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))

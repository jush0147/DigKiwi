"""Run both real commands for every pair. Never replace a seed or drop a top-out."""

import gzip
import json
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build import REL
from frozen import HASHES, INDICES, MODELS, N_SHARDS, RUNNER, digest, inputs


def decode(raw, seed, mode):
    h, *ts, end = map(json.loads, raw.splitlines())
    assert h == {
        "seed": str(seed),
        "source": "uniform",
        "limit": 161 if mode == "161" else None,
        "audit": False,
        "panel": "margin",
        "cache": "on",
        "policy": "bc4-h10-b36-m-v1",
    }
    assert (
        end["status"] in ("finish", "topout", "excluded", "censored")
        and end["cpu_us"] > 0
    )
    stop = ts.pop()["stop"] if end["status"] == "excluded" else None
    assert len(ts) == end["pieces"] and (end["cleared"] == 100) == (
        end["status"] == "finish"
    )
    if stop:
        assert (
            mode == "161"
            and stop["remaining"] == 100 - end["cleared"] > stop["non_o_upper"]
        )
    for i, t in enumerate(ts):
        assert t["turn"] == i and len(t["q"]) == 5
        nxt = ts[i + 1]["remaining"] if i + 1 < len(ts) else 100 - end["cleared"]
        assert t["remaining"] - nxt in (0, 1)
    return ts, stop, end


def compare(full, cap, seed, checker):
    seq, nothing, end = decode(full, seed, "full")
    ts, stop, early = decode(cap, seed, "161")
    assert not nothing and len(ts) <= len(seq)
    checker.check_log(seq, None, True)
    checker.check_log(ts + ([stop] if stop else []), 161, True)
    for t, v in zip(ts, seq):
        assert checker.stable(t) == dict(
            checker.stable(v), non_o_upper=t["non_o_upper"]
        )
    if stop:
        assert checker.public(stop) == checker.public(seq[len(ts)])
    else:
        assert len(ts) == len(seq) and early["status"] == end["status"]
    assert (early["status"] == "finish") == (
        end["status"] == "finish" and len(seq) <= 161
    )
    return {
        "full_status": end["status"],
        "pieces": end["pieces"],
        "cleared": end["cleared"],
        "full_us": end["cpu_us"],
        "cap_status": early["status"],
        "locks": len(ts),
        "dug": early["cleared"],
        "cap_us": early["cpu_us"],
        "upper": stop["non_o_upper"] if stop else None,
        "at161": 100 - seq[161]["remaining"] if len(seq) > 161 else end["cleared"],
        "nodes": sum(t["nodes"] for t in seq),
        "cap_nodes": sum(t["nodes"] for t in ts),
        "full_sha256": digest(full),
        "cap_sha256": digest(cap),
        "path_sha256": digest(json.dumps([t["path"] for t in seq]).encode()),
        "opening": digest(json.dumps(checker.public(seq[0])).encode()),
    }


def run_job(phase, slot, models, tree, bins, out):
    seeds = inputs()
    assert 0 <= slot < N_SHARDS[phase]
    assert (
        len(models) == len(set(models))
        and models[0] == "BC4"
        and set(models) <= set(MODELS)
    )
    if phase == "screen":
        assert tuple(models) == MODELS
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=tree, text=True
        ).strip()
        == RUNNER
    )
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=tree, check=True)
    sys.path.insert(0, str((tree / "research/astra_joint").resolve()))
    import analyze as checker

    manifest = json.loads((bins / "manifest.json").read_text())
    assert manifest["runner"] == RUNNER and manifest["models"] == HASHES
    for name in models:
        assert digest((bins / name / REL).read_bytes()) == HASHES[name]
        exe = bins / name / "digkiwi-hunt"
        assert digest(exe.read_bytes()) == manifest["executables"][name]
        exe.chmod(0o755)
    cpu = next(
        x.split(":", 1)[1].strip()
        for x in Path("/proc/cpuinfo").read_text().splitlines()
        if x.startswith("model name")
    )
    assert platform.machine() == "x86_64"
    logs = out / "raw"
    logs.mkdir(parents=True, exist_ok=True)

    def attempt(index, name):
        seed = seeds[index]
        # Randomize paired order independent of outcomes and CPU speed.
        rev = int(digest(f"mode/{index}/{name}".encode()), 16) % 2
        modes = ["full", "161"] if rev else ["161", "full"]
        trace = {}
        for mode in modes:
            start = time.monotonic()
            p = subprocess.run(
                ["./digkiwi-hunt", str(seed), "uniform", mode, "on", "margin"],
                cwd=bins / name,
                stdout=subprocess.PIPE,
                check=True,
            )
            trace[mode] = p.stdout
            (logs / f"{index}-{name}-{mode}.gz").write_bytes(
                gzip.compress(p.stdout, compresslevel=3, mtime=0)
            )
            print(
                "DONE",
                index,
                name,
                mode,
                round(time.monotonic() - start, 2),
                flush=True,
            )
        return dict(
            index=index,
            seed=str(seed),
            cohort=phase,
            slot=slot,
            model=name,
            model_hash=HASHES[name],
            cpu=cpu,
            first=modes[0],
            binary=manifest["executables"][name],
            **compare(trace["full"], trace["161"], seed, checker),
        )

    indices = INDICES[phase][slot :: N_SHARDS[phase]]
    workers = min(4, len(os.sched_getaffinity(0)))
    print(phase, slot, models, list(indices), cpu, workers, flush=True)
    # Give all models for a seed the same VM. Shuffle the queue to spread load.
    order = sorted(
        ((i, m) for i in indices for m in models),
        key=lambda x: digest(f"order/{x[0]}/{x[1]}".encode()),
    )
    with (
        (out / f"{phase}-{slot:02}.jsonl").open("x") as f,
        ThreadPoolExecutor(workers) as pool,
    ):
        work = [pool.submit(attempt, *item) for item in order]
        for w in work:
            f.write(json.dumps(w.result(), sort_keys=True) + "\n")
            f.flush()


if __name__ == "__main__":
    run_job(
        sys.argv[1],
        int(sys.argv[2]),
        sys.argv[3].split(","),
        Path("runner"),
        Path("bins"),
        Path("out"),
    )

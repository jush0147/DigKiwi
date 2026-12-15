"""Compare prewritten circuit designs in a separate, resumable development simulator."""

import gzip
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

if "--packing" in sys.argv:
    import packing
    from packing import BASES, MENUS, make

    CUTS = packing.CUTS[1:]
    OFFSET = 6
elif "--pressure" in sys.argv:
    import pressure
    from pressure import BASES, MENUS, make

    CUTS = pressure.CUTS[1:]
    OFFSET = 7
elif "--balance" in sys.argv:
    from balance import BASES, CUTS, MENUS, make

    OFFSET = 7
else:
    from circuit import BASES, CUTS, MENUS, make

    OFFSET = 4

REV = "7945702d43f4b29890558455e2d4617ab03c709b"
RUNNER = Path("runner").resolve()
OUT = Path("out").resolve()
REL = Path("models/spatial_bc4.txt")
ARGS = [
    "cargo",
    "build",
    "--release",
    "--locked",
    "-p",
    "blockfish",
    "--features",
    "block-stacker,zero-profile",
]
ENV = dict(os.environ, RUSTFLAGS="-C target-cpu=x86-64-v3")


def prepare():
    assert (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RUNNER)
        .decode()
        .strip()
        == REV
    )
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=RUNNER, check=True)
    # Separate development example. No changes to the search, the simulator,
    # or the official executable. Skip only the already played prefix.
    src = (
        (RUNNER / "blockfish-engine/src/bin/hunt.rs")
        .read_text()
        .split("#[cfg(test)]")[0]
    )
    src = src.replace("../../examples/support/formal.rs", "support/formal.rs")
    i = src.index("    assert!(\n        std::fs::read(file)")
    j = src.index("    let mut model", i)
    src = (
        src[:i]
        + '    let stop: usize = env::var("STOP").unwrap().parse().unwrap();\n'
        + src[j:]
    )
    src = src.replace("assert!(!reference.is_empty());", "")
    src = src.replace(
        "if audit {\n            for (k, v)",
        """if r <= stop {
            println!("{}",json!({"checkpoint":rec}));
            break "checkpoint";
        }
        if pieces < reference.len() {
            for (k, v)""",
    )
    i = src.index("        let sample =")
    j = src.index("        let inputs =", i)
    src = src[:i] + "        let sample = pieces >= reference.len();\n" + src[j:]
    src = src.replace(
        "if audit {\n                assert_eq!(reference",
        "if pieces < reference.len() {\n                assert_eq!(reference",
    )
    src = src.replace("    let mut first_tail = true;", "")
    assert "checkpoint" in src and "assert_eq!(reference" in src
    dest = RUNNER / "blockfish-engine/examples/bc4_compare.rs"
    assert not dest.exists() or dest.read_text() == src
    dest.write_text(src)
    try:
        subprocess.run(
            ARGS + ["--example", "bc4_compare"], cwd=RUNNER, env=ENV, check=True
        )
    finally:
        dest.unlink()


def rank(rec):
    # Approximate additional work on a tied or near-tied public checkpoint.
    # Account for shared cover only once. Ignore hidden pieces and holes.
    if not rec:
        return 0.0
    g = rec["g"]
    cells = rec["rows"][g:]
    holes = [1023 ^ x for x in rec["rows"][:g][::-1]]
    mask = 0
    cost = 0.0
    for bit in holes[:2]:
        mask |= bit
    for row in cells:
        if row & mask:
            cost += (10 - row.bit_count()) * 0.095
    h = [
        max((i + 1 for i, r in enumerate(cells) if r >> c & 1), default=0)
        for c in range(10)
    ]
    covered = sum(h) - sum(x.bit_count() for x in cells)
    cost += 0.35 * covered + 0.04 * max(h)
    for bit, weight in zip(holes, [0.43, 0.24, 0.12]):
        cost += weight * sum(bool(bit & row) for row in cells)
    return cost + {"O": 0.32, "I": -0.32}.get(rec["hold"], 0)


def play(base, plan, prefix, stop):
    candidate = make(base, plan)
    d = Path("jobs") / plan[-1]
    (d / REL).parent.mkdir(exist_ok=True, parents=True)
    (d / REL).write_bytes(candidate)
    result = subprocess.run(
        [
            RUNNER / "target/release/examples/bc4_compare",
            "1234567",
            "uniform",
            "audit",
            "on",
            "margin",
        ],
        cwd=d,
        input=b"".join(json.dumps(t).encode() + b"\n" for t in prefix),
        stdout=subprocess.PIPE,
        env=dict(ENV, STOP=str(stop)),
        check=True,
    )
    _, *moves, end = map(json.loads, result.stdout.splitlines())
    assert end["status"] == ("checkpoint" if stop else "finish"), end
    checkpoint = moves.pop()["checkpoint"] if stop else None
    assert len(prefix) + len(moves) == end["pieces"]
    record = dict(
        end,
        expert=plan[-1],
        penalty=round(rank(checkpoint), 4),
        hash=sha256(candidate).hexdigest(),
    )
    return record, prefix + moves


def compare(slot):
    base = BASES[slot // 4]
    plan = []
    history = []
    moves = []
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for i, cut in enumerate((*CUTS, 0)):
            prefix = (
                [t for t in moves if t["remaining"] > CUTS[i - 1] + 11] if i else []
            )
            stop = cut + OFFSET if cut else 0
            menu = MENUS[(slot + i) % 4]
            tests = [
                pool.submit(play, base, plan + [name], prefix, stop) for name in menu
            ]
            trial = [x.result() for x in tests]
            best, moves = min(trial, key=lambda x: x[0]["pieces"] + x[0]["penalty"])
            plan.append(best["expert"])
            history.append(
                {
                    "cut": cut,
                    "stop": stop,
                    "replayed": len(prefix),
                    "tests": [t for t, _ in trial],
                    "chosen": best["expert"],
                }
            )
            print(
                "STAGE",
                i,
                plan,
                [(r["pieces"], r["penalty"]) for r, _ in trial],
                flush=True,
            )
            (OUT / "design.json").write_text(
                json.dumps(
                    {"slot": slot, "base": base, "plan": plan, "history": history},
                    indent=2,
                )
                + "\n"
            )
    (OUT / "screen.gz").write_bytes(gzip.compress(json.dumps(moves).encode(), mtime=0))
    return make(base, plan)


def verify(candidate):
    old = (RUNNER / REL).read_bytes()
    d = Path("official")
    (d / REL).parent.mkdir(parents=True, exist_ok=True)
    (d / REL).write_bytes(candidate)
    try:
        (RUNNER / REL).write_bytes(candidate)
        subprocess.run(
            ARGS + ["--bin", "digkiwi-hunt"], cwd=RUNNER, env=ENV, check=True
        )
        shutil.copy2(RUNNER / "target/release/digkiwi-hunt", d)
    finally:
        (RUNNER / REL).write_bytes(old)

    def run(mode):
        p = subprocess.run(
            ["./digkiwi-hunt", "1234567", "uniform", mode, "on", "margin"],
            cwd=d,
            check=True,
            stdout=subprocess.PIPE,
        )
        (OUT / (mode + ".jsonl.gz")).write_bytes(gzip.compress(p.stdout, mtime=0))
        print("OFFICIAL", mode, json.loads(p.stdout.splitlines()[-1]), flush=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, ["161", "full"]))


if __name__ == "__main__":
    prepare()
    verify(compare(int(sys.argv[1])))

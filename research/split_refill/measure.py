"""Single-process timings of the old generator, the new generator and the decision certificates."""

from pathlib import Path
import resource
import subprocess
import sys
import time

target = Path("target")
runs = [
    ("reference", "reference 0"),
    ("full", "split-refill 0"),
    ("stagefirst11", "split-refill policy first 1 1 stage"),
    ("stagefirst21", "split-refill policy first 2 1 stage"),
    ("stagefirst22", "split-refill policy first 2 2 stage"),
    ("stagecurve", "split-refill policy curve stage"),
    ("curve", "split-refill policy curve"),
    ("wait", "split-refill policy curve wait"),
    ("rounded", "split-refill policy rounded stage"),
    ("uniform", "split-refill policy uniform stage"),
]


def measure(label, cmd):
    with (
        (target / "data").open("rb") as src,
        (target / label).open("wb") as out,
        (target / (label + "-log")).open("wb") as log,
    ):
        prev = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.monotonic()
        subprocess.run(
            ("target/release/" + cmd).split(),
            stdin=src,
            stdout=out,
            stderr=log,
            check=True,
        )
        elapsed = time.monotonic() - start
        used = resource.getrusage(resource.RUSAGE_CHILDREN)
    if label in ("reference", "full"):
        assert (target / label).read_bytes() == (target / "warm").read_bytes()
    print(
        label,
        *[
            round(x, 4)
            for x in [
                elapsed,
                used.ru_utime - prev.ru_utime,
                used.ru_stime - prev.ru_stime,
            ]
        ],
        flush=True,
    )


for label, cmd in runs:
    if len(sys.argv) == 1 or label in sys.argv[1:]:
        measure(label, cmd)
        if label == "full":
            assert (target / "full-log").read_bytes() == (
                target / "report"
            ).read_bytes()

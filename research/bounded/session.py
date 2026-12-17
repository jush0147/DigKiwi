"""Budgeted stopping controller, also usable for a real-clock local dry run."""
import argparse
import contextlib
import json
import math
from pathlib import Path
import secrets
import subprocess
import time

SLOT = 250_000       # microseconds, never faster than four locks/sec
SETUP = 3_000_000    # charged for every start including the first
LIMIT = 161
TARGET = 100
BUDGETS = [(180, 5), (60, 1), (120, 4), (300, 5)]
RULES = ("play", "bound", "reserve")


def duration(row):
    # Planning plus a fixed observation allowance and per-button cost.
    return max(SLOT, row["wall_us"] + 40_000 + 5_000 * row["inputs"])


def guard(p, d):
    # Compare a normal approximation to the deficit with starting over.
    # This heuristic has no authority to certify an impossible position.
    frac = (LIMIT - p) / LIMIT
    return d < TARGET - 0.54 * (LIMIT-p) - (TARGET - 0.54*LIMIT) * math.sqrt(frac)


def stop(rule, p, d, upper, remaining, another):
    """Only information available before deciding on the next placement."""
    if remaining < SLOT:
        return "time"
    if rule != "play" and upper < TARGET - d:
        return "bound"
    # At most one voluntary sacrifice in a session. Keep a full run in
    # reserve just before spending the last possible quarter-second.
    if (rule == "reserve" and another and p >= 14
            and 0 <= remaining - (SETUP + LIMIT*SLOT) < SLOT and guard(p, d)):
        return "reserve"
    return None


def replay(games, seconds, cap, rule, ideal=False):
    """Replay chronological public information. No ranking of starts."""
    left = seconds * 1_000_000
    starts, ends = [], []
    for game in games[:cap]:
        if left < SETUP + TARGET*SLOT:
            break
        left -= SETUP
        starts.append(left)
        for row in game:
            if "status" in row:
                status = row["status"]
                break
            status = stop(rule, row["turn"], TARGET - row["remaining"],
                          row["non_o_upper"], left, len(starts) < cap)
            if status:
                break
            cost = SLOT if ideal else duration(row)
            if left < cost:
                left = 0
                status = "time"
                break
            left -= cost
        ends.append(status)
        if status == "finish":
            break
    return starts, ends, left


def live(binary, arm, seconds, cap, rule):
    """Self-contained simulator only. No network or client interaction."""
    deadline = time.monotonic_ns() // 1000 + seconds * 1_000_000

    def remaining():
        return deadline - time.monotonic_ns() // 1000

    for i in range(cap):
        if remaining() < SETUP + TARGET*SLOT:
            return
        seed = secrets.randbits(64)
        print(f"start {i+1} {seed}", flush=True)
        t0 = time.monotonic()
        with subprocess.Popen([binary, str(seed), arm, "step"], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            with contextlib.closing(proc.stdin):
                time.sleep(max(0., SETUP/1e6 - (time.monotonic()-t0)))
                while True:
                    row = json.loads(proc.stdout.readline())
                    if "status" in row:
                        print(row["status"], row["pieces"], row["cleared"], flush=True)
                        if row["status"] == "finish":
                            return
                        break
                    p, d = row["turn"], row["cleared"]
                    reason = stop(rule, p, d, row["upper"], remaining(), i+1 < cap)
                    if reason:
                        print(reason, p, d, flush=True)
                        break
                    before = time.monotonic()
                    proc.stdin.write("go\n")
                    proc.stdin.flush()
                    move = json.loads(proc.stdout.readline())
                    if "status" in move:
                        raise RuntimeError(move)
                    wait = duration(move)/1e6 - (time.monotonic()-before)
                    time.sleep(max(0., wait))
                    if remaining() < 0:
                        print("time", p, d, flush=True)
                        return
                    print(p+1, move["path"], "HD", flush=True)
        if proc.returncode:
            raise RuntimeError(proc.returncode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("arm", choices=["flux", "kite", "tilt"])
    parser.add_argument("--rule", choices=RULES, default="bound")
    parser.add_argument("--seconds", type=int, default=180)
    parser.add_argument("--starts", type=int, default=5)
    args = parser.parse_args()
    live(args.binary, args.arm, args.seconds, args.starts, args.rule)

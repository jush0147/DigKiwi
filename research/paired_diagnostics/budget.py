"""Retrospective time sensitivity. These shards do not retain per-turn times."""
import argparse
import csv
from pathlib import Path

import numpy as np

from diagnose import ARMS, load, paired_hit


def exchange(first, second, discard):
    """Compare retaining the first start vs one swap. No retry on an early topout."""
    # Actual consecutive pairs, in the original draw order.
    drop = discard[::2]
    keep = first[::2]
    result = np.where(drop, second[1::2], keep)
    diff = paired_hit(result, keep)
    # Mean over all ordered pairs of distinct openings, excluding i==j.
    # This removes ordering noise. It does not increase the sample size.
    n = len(first)
    lost = int(sum(discard & first))
    won = (int(discard.sum())*int(second.sum())-int(sum(discard & second))) / (n-1)
    return dict(pairs=n//2, swaps=int(drop.sum()), stay=diff["reference"],
                swap_rule=diff["candidate"], rescued=diff["only_candidate"],
                lost=diff["only_reference"], both=diff["both"],
                avg_starts=float(1+discard.mean()), lost_per_5000=lost,
                second_hits_per_5000=won, rate=float(first.mean()+(won-lost)/n),
                stay_rate=float(first.mean()))


def rows():
    p, c, _, moves, _ = load()
    for i, arm in enumerate(ARMS):
        for duration in (180,190):
            for ms in (570,585,600,620,650):
                # 10 s setup per start. Only the 100th lock can trigger an exchange.
                left = (duration*1000-20000-100*ms)//ms
                for cutoff in (54,55,56,57):
                    live = (moves[:,i]>100)
                    drop = live & (c[100][:,i]<cutoff)
                    for target in ("finish161","ge90","finish170","finish175"):
                        limit = 161 if target=="ge90" else int(target[6:])
                        hit = c[161][:,i]>=90 if target=="ge90" else p[:,i]<=limit
                        fresh = hit & (left>=161) if target=="ge90" else hit & (p[:,i]<=left)
                        yield dict(arm=arm, seconds=duration, ms=ms, second_budget=left,
                                   keep_from=cutoff, target=target, **exchange(hit, fresh, drop))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    records = list(rows())
    with args.out.open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

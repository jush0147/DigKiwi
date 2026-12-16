#!/usr/bin/env python3
"""Verify block-stacker's CheeseRefillMode::JstrisOfficial against two real
official Jstris 100L Cheese Race replays in jstris-replay-reconstructor/data/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/antigravity/jush0147/jstris-replay-reconstructor")
from jstris_replay import JstrisSimulator, decode_replay_code  # noqa: E402


def main() -> None:
    results = {}
    for fname in ("sample_100l_cheese_replay.txt", "sample_100l_cheese_replay_2.txt"):
        raw = Path("/home/antigravity/jush0147/jstris-replay-reconstructor/data/" + fname).read_text().strip()
        rep = decode_replay_code(raw)
        sim = JstrisSimulator(rep)
        sim.run()
        mismatches = []
        spawned = len(sim.initial_garbage_events)
        for p in sim.placements:
            lc = p.lines_cleared
            ds = p.garbage_lines_cleared_on_turn
            g_ac = p.garbage_height_after_clear
            actual_added = sum(e["lines"] for e in p.garbage_added_after_placement)
            unspawned = 100 - spawned
            if lc == 0:
                exp = min(unspawned, max(0, 9 - g_ac))
            elif ds == 0:
                exp = 0
            elif g_ac < 3:
                exp = min(unspawned, 1)
            else:
                exp = 0
            if actual_added != exp:
                mismatches.append(
                    {
                        "turn": p.turn_index,
                        "lines_cleared": lc,
                        "ds": ds,
                        "g_after_clear": g_ac,
                        "unspawned": unspawned,
                        "actual_added": actual_added,
                        "expected_by_block_stacker": exp,
                    }
                )
            spawned += actual_added
        results[fname] = {
            "seed": rep.metadata.seed,
            "pmode": rep.metadata.pmode,
            "total_placements": len(sim.placements),
            "initial_garbage": len(sim.initial_garbage_events),
            "total_spawned": spawned,
            "refill_mismatches_count": len(mismatches),
            "refill_mismatches": mismatches[:10],
        }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

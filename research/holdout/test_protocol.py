"""Test panel completeness and selection on synthetic summaries. No new games."""

import json
import tempfile
import unittest
from pathlib import Path

import collect
from frozen import HASHES, INDICES, MODELS, N_SHARDS, inputs, promote, utility, weights


def pretend():
    seeds = inputs()
    for phase, idx in INDICES.items():
        for i in idx:
            for m, c in zip(MODELS, [181, 174, 173, 172, 180], strict=True):
                yield {
                    "index": i,
                    "model": m,
                    "pieces": c,
                    "full_status": "finish",
                    "seed": str(seeds[i]),
                    "opening": i,
                    "cpu": "mock",
                    "slot": (i - idx.start) % N_SHARDS[phase],
                    "binary": m,
                    "model_hash": HASHES[m],
                    "cohort": phase,
                    "full_us": 1000000,
                    "cap_us": 600000,
                    "locks": 121,
                    "dug": 64,
                    "cap_status": "excluded",
                    "upper": 35,
                }


class Protocol(unittest.TestCase):
    def test_all(self):
        weights()
        rows = list(pretend())
        screen = rows[:1280]
        self.assertEqual(promote(screen), ["BC4", "merge", "contours"])
        with self.assertRaises(AssertionError):
            collect.check(screen[:-1], "screen", MODELS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            keep = promote(screen)
            (root / "a.jsonl").write_text(
                "".join(
                    json.dumps(t) + "\n"
                    for t in rows
                    if t["cohort"] == "screen" or t["model"] in keep
                )
            )
            collect.emit("confirm", root, root / "report")
            self.assertEqual(
                len((root / "report/games.jsonl").read_text().splitlines()), 3584
            )
        screen[-1]["pieces"] = 167
        self.assertEqual(promote(screen)[1], "rebuild1")
        self.assertEqual(utility(screen[-1]), 14)
        screen[-1]["full_status"] = "topout"
        self.assertEqual(utility(screen[-1]), 0)


if __name__ == "__main__":
    unittest.main()

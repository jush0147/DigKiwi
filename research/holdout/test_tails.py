"""Exercise paired inference including rare hits and failed runs."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from frozen import MODELS, promote
from tails import analyze, bootstrap, describe, exact, paired
from test_protocol import pretend


class Inference(unittest.TestCase):
    def test_rates(self):
        rows = [dict(t, at161=90, path_sha256="mock") for t in list(pretend())[:10:5]]
        rows[0].update(
            pieces=161, cap_status="finish", upper=None, dug=100, locks=161, at161=100
        )
        rows[1].update(pieces=162)
        s, t = describe("mock", rows)
        self.assertEqual(s["points"], 39)
        self.assertAlmostEqual(t[0]["hits_h"], 3000)
        self.assertAlmostEqual(t[1]["hits_h"], 3600)
        self.assertAlmostEqual(exact(0, 768)["upper95"], 1 - 0.05 ** (1 / 768))
        baseline = [dict(r, full_status="topout") for r in rows]
        self.assertEqual(next(paired("mock", baseline, rows))["challenger_only"], 1)

    def test_resampling(self):
        rows = [dict(t, at161=90, path_sha256="mock") for t in pretend()]
        screen = rows[:1280]
        names = promote(screen)
        keep = [r for r in rows[1280:] if r["model"] in names]
        with TemporaryDirectory() as tmp:
            analyze(
                [
                    ("screen", screen, MODELS),
                    ("confirm", keep, names),
                    ("pooled", screen + keep, names),
                ],
                Path(tmp),
            )
            self.assertEqual(
                len((Path(tmp) / "thresholds.csv").read_text().splitlines()), 331
            )
        reference = [r for r in keep if r["model"] == "merge"]
        for i, r in enumerate(reference):
            r["pieces"] = 165 + i % 25
            r["full_us"] += i * 5000
        for metric in bootstrap("confirm", {"BC4": reference, "copy": reference}):
            for k in ("delta", "lo95", "hi95", "bonf_lo", "bonf_hi"):
                self.assertEqual(metric[k], 0)


if __name__ == "__main__":
    unittest.main()

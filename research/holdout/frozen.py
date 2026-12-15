"""Immutable inputs for the paired DigKiwi holdout."""

import csv
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNNER = "7945702d43f4b29890558455e2d4617ab03c709b"
HASHES = {
    "BC4": "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
    "widefit": "ef417ca6fbf97816e62168ad5f9b7c9e9bdc8089a8148ddbb8d7a0baf6d265c3",
    "contours": "3a133360dd797d03ce0cf948201fa06d3121ce20777276864aae842395976807",
    "merge": "1f38cd7038c172f4b462edc8f3f5a7999bf114d528a9ab2af279b82b27c672ae",
    "rebuild1": "3ef5c30823bdaee388f05479bd30f761e92e02584041fa773a211d226e9302a6",
}
MODELS = tuple(HASHES)
SEED_HASH = "cf7e15b69cb3cea27ea32f52034ac1238ff44523140510de393f98e20d285384"
N_SHARDS = {"screen": 40, "confirm": 60}
INDICES = {"screen": range(256), "confirm": range(256, 1024)}
THRESHOLDS = (161, 165, 167, 168, 170, 172, 175, 178, 180, 185)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inputs():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    salt = (HERE / "salt.txt").read_text().strip()
    f = HERE / "seeds.csv"
    assert digest(f.read_bytes()) == SEED_HASH
    with f.open() as stream:
        seeds = []
        for i, row in enumerate(csv.DictReader(stream)):
            raw = hashlib.sha256(f"DigKiwi/paired-v1/{salt}/{i}".encode()).digest()
            seed = int.from_bytes(raw[:8], "big")
            assert row["seed"] == str(seed) and int(row["index"]) == i
            assert i in INDICES[row["cohort"]]
            seeds.append(seed)
    assert len(seeds) == len(set(seeds)) == 1024 and min(seeds) > 1234567
    return seeds


def weights():
    # Verify byte identity, including spelling and whitespace of every number.
    sys.path.insert(0, str(ROOT / "research/hidden"))
    import brain

    sys.path.pop(0)
    sys.path.insert(0, str(ROOT / "research/rebuild"))
    import circuit

    sys.path.pop(0)
    with (ROOT / "research/rebuild/results.csv").open() as f:
        spec = next(x for x in csv.DictReader(f) if x["id"] == "rebuild1")
    wide = brain.parent_weights()
    data = {
        "BC4": (ROOT / "models/spatial_bc4_m5005.txt").read_bytes(),
        "widefit": wide,
        "contours": brain.make(wide, "contours", 0.8),
        "merge": (ROOT / "models/spatial_bc4.txt").read_bytes(),
        "rebuild1": circuit.make(spec["base"], spec["plan"].split()),
    }
    assert {n: digest(d) for n, d in data.items()} == HASHES
    return data


def utility(row):
    # Integrated low-tail CDF: one point per threshold passed, from 161..180.
    return (
        max(0, 181 - max(161, row["pieces"])) if row["full_status"] == "finish" else 0
    )


def hit(row, limit):
    return row["full_status"] == "finish" and row["pieces"] <= limit


def promote(screen):
    """Select at least two challengers and keep all actual record breakers."""
    scores = {}
    for name in MODELS[1:]:
        group = [r for r in screen if r["model"] == name]
        assert len(group) == 256
        hours = sum(r["full_us"] for r in group) / 3.6e9
        scores[name] = (
            sum(hit(r, 161) for r in group),
            sum(hit(r, 167) for r in group),
            sum(utility(r) for r in group) / hours,
            sum(hit(r, 175) for r in group) / hours,
            -hours,
        )
    ranked = sorted(scores, key=scores.get, reverse=True)
    return ["BC4"] + [m for m in ranked if m in ranked[:2] or scores[m][1] > 0]


if __name__ == "__main__":
    print(len(inputs()), {n: digest(d) for n, d in weights().items()})

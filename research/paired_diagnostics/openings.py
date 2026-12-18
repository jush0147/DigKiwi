"""Recompute public opening features only. No outcomes are read in this pass."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess

from corpus import neon_seeds


def generate(release, output):
    def one(seed):
        # The simulator host alone needs a seed. Strip everything but Observation
        # and the public first choice. No outcome or next observation is kept.
        trace = subprocess.check_output([release / "digkiwi-play", "--strategy", "kite",
                                         "--seed", str(seed), "--limit", "1", "--trace"])
        first, terminal = map(json.loads, trace.splitlines())
        if terminal["seed"] != str(seed) or terminal["source"] != "reject":
            raise ValueError("wrong replay")
        obs = first["observation"]
        if (obs["locked"], obs["hold"], obs["remaining"], obs["garbage_rows"],
                len(obs["next"])) != (0, None, 100, 9, 5):
            raise ValueError("unexpected initial observation")
        return obs, first["decision"]

    def batch(seeds):
        rows = list(map(one, seeds))
        data = "".join(json.dumps(obs) + "\n" for obs, _ in rows)
        lines = subprocess.check_output([release / "examples" / "pivotal_probe",
                                         "flux", "wide", "pivot"], input=data, text=True)
        for (obs, kite), line in zip(rows, lines.splitlines(), strict=True):
            p = json.loads(line)
            actions = {arm: r["decision"] for arm, r in p.items()}
            actions["kite"] = kite
            yield dict(observation=obs, choices=actions, work=p["pivot"]["work"])

    seeds = neon_seeds()
    chunks = [seeds[i:i+50] for i in range(0, len(seeds), 50)]
    with ThreadPoolExecutor(4) as pool:
        rows = [row for group in pool.map(lambda chunk: list(batch(chunk)), chunks)
                for row in group]
    raw = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows)
    output.write_bytes(gzip.compress(raw.encode(), mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    generate(**vars(parser.parse_args()))

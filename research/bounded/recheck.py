"""Re-run frozen seeds from the draw, excluding timing fields from comparison."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from run import PARTICLES, TILT, jobs, name


def compare(expected, actual):
    prev, curr = [list(map(json.loads, blob.splitlines())) for blob in (expected, actual)]
    if len(prev) != len(curr):
        raise ValueError(f"record count {len(prev)} vs {len(curr)}")
    for i, (a,b) in enumerate(zip(prev,curr)):
        for key in ("wall_us", "cpu_us"):
            a.pop(key, None)
            b.pop(key, None)
        if a != b:
            fields = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
            raise ValueError(f"record {i} changed fields {fields}")


def main(archive, release, all_games, split):
    with zipfile.ZipFile(archive) as z:
        draw = json.loads(z.read("draw.json"))
        hashes = json.loads(z.read("hashes.json"))
        for kind, i, seed, arm in jobs(draw["key"]):
            if kind == "split" and not split:
                continue
            if not all_games and i and (kind, i, arm) != ("blind", 92, "tilt"):
                continue
            file = name(kind, i, arm)
            print(file, seed, flush=True)
            blob = z.read(file)
            if hashlib.sha256(blob).hexdigest() != hashes[file]:
                raise ValueError(f"archive mismatch for {file}")
            args = [release/"bounded", str(seed)] if kind == "blind" else [
                release/"split_study", str(seed), str(PARTICLES), str(TILT)]
            compare(gzip.decompress(blob), subprocess.check_output([*args, arm]))
    print("All requested records matched apart from timing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("release", type=Path)
    parser.add_argument("--all-games", action="store_true", help="Use every index, not just the sample")
    parser.add_argument("--split", action="store_true", help="Also run the slow particle estimates")
    main(**vars(parser.parse_args()))

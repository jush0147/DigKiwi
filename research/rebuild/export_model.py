"""Export a named, frozen design without running any game."""

import argparse
import csv
from pathlib import Path

from verify import HERE, digest, rebuild


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Candidate id from results.csv")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    with (HERE / "results.csv").open() as f:
        row = next((r for r in csv.DictReader(f) if r["id"] == args.name), None)
    if row is None:
        parser.error(f"Unknown candidate {args.name!r}")
    blob = rebuild(row)
    if digest(blob) != row["sha256"]:
        raise ValueError("The reconstructed model does not match the tested weights")
    args.destination.write_bytes(blob)
    print(row["sha256"], args.destination)


if __name__ == "__main__":
    main()

"""Build matched synthetic leaf continuations on the old corrected training data."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

DATA = Path(__file__).resolve().parents[1] / "neon_baseline/results/corrected.zip"


def inputs(index):
    with ZipFile(DATA) as archive:
        records = gzip.decompress(archive.read(f"corrected-{index:03}-kite.jsonl.gz"))
    for t in list(map(json.loads, records.splitlines()))[:-1]:
        i = t['turn']
        # Partition by whole trajectory, never by individual leaf.
        test = index >= 240
        if i >= 140 or i % (5 if test else 2) != index % (5 if test else 2):
            continue
        obs = dict(locked=i, current=t["cur"], next=t["q"], hold=t["hold"], rows=t["rows"],
                   remaining=t["remaining"], garbage_rows=t["g"])
        yield json.dumps([index*1000+i, 96 if test else 24, obs])+"\n"


def create(binary, folder, count):
    folder.mkdir(parents=True, exist_ok=True)
    def sample(i):
        data = "".join(inputs(i)).encode()
        out = subprocess.check_output([binary], input=data)
        (folder / f"{i:03}.gz").write_bytes(gzip.compress(out, mtime=0))
    with ThreadPoolExecutor(4) as pool:
        for i, _ in enumerate(pool.map(sample, range(count))):
            if i % 10 == 0:
                print(i, flush=True)


if __name__ == "__main__":
    create(sys.argv[1], Path(sys.argv[2]), 300)

"""Reproducible public offline 100L panel with the existing Windows driver."""
import concurrent.futures
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def generate(job):
    policy, seed = job
    path = Path("target/bag_cap") / f"{policy}-{seed}.jsonl.gz"
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        with gzip.open(path,"rb") as f:
            rows=f.read().splitlines()
        result=json.loads(rows[-1])
        assert result["status"]=="finish" and result["pieces"]==len(rows)-1
        assert result["strategy"]==policy and int(result["seed"])==seed
        return
    raw = subprocess.check_output([sys.argv[1], "--strategy", policy, "--seed", str(seed), "--trace"])
    result = json.loads(raw.splitlines()[-1])
    assert result["status"] == "finish" and result["pieces"] == len(raw.splitlines()) - 1
    path.write_bytes(gzip.compress(raw, mtime=0))
    print(policy, seed, result["pieces"], flush=True)


if __name__ == "__main__":
    jobs = [(p, int.from_bytes(hashlib.sha256(f"DigKiwi/bag-cap/v1/{i}".encode()).digest()[:8], "big"))
            for i in range(64) for p in ("wide_v2", "convert")]
    jobs += [("wide_v2", 13561664937333871548), ("convert", 8927141098130747419)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(generate, jobs))

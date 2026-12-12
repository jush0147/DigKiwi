"""Re-run unmodified decisions, matching each move and node count to the archive."""
import os
import subprocess
import gzip
import json
from trace import here, data, game, read, run, ThreadPoolExecutor


def collect(r):
    i = r["index"]
    args = [game, r["seed"], "9", "0", "formal", "nine", here.parent/"nine.json"]
    records = []
    with gzip.open(data/"train"/f"{i:03}-nine.gz") as f:
        next(f)
        with subprocess.Popen(args, env=dict(os.environ,NINE_TRACE_ROOTS="1"),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as p:
            try:
                for line in p.stdout:
                    if line.startswith(b"NINE_ROOTS "):
                        records.append(json.loads(line.split(b" ",1)[1]))
                    elif line.startswith(b"{") and "turn" in (step := json.loads(line)):
                        assert step == json.loads(next(f))
                        assert len(records) == step["turn"]+1
                        if len(records) == r["first_loss"][1]:
                            break
            finally:
                p.terminate()
        assert len(records) == r["first_loss"][1]
    print(i, len(records), flush=True)
    return records


if __name__ == "__main__":
    pilot = json.loads((here/"pilot.json").read_text())
    with ThreadPoolExecutor(2) as pool:
        traces = dict(zip([str(r["index"]) for r in pilot], pool.map(collect,pilot)))
    (here/"roots.json.gz").write_bytes(gzip.compress(json.dumps(traces).encode(),mtime=0))

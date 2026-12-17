"""Reconstruct historical sources, verify bag boundaries and rerun paired costs."""
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
data = out.parent / "paired_training"
sys.path.insert(0, str(data))
from splits import seed

bins = Path(sys.argv[1]).resolve()
pieces = "IOTSZJL"
mask64 = (1 << 64) - 1

def check_bags(sequence):
    for start in range(0, len(sequence), 7):
        group = sequence[start:start+7]
        assert set(group) <= set(pieces) and len(set(group)) == len(group)

def history(turns):
    sequence = ""
    for t, row in enumerate(turns):
        observation = row["cur"] + "".join(row["q"])
        assert len(observation) == 6
        if t:
            previous = turns[t-1]
            extra = 1 + int(previous["hold"] is None and previous["path"].startswith("[Hold"))
            assert sequence[-(6-extra):] == observation[:-extra]
            sequence += observation[-extra:]
        else:
            sequence = observation
        check_bags(sequence)
        partial = sequence[len(sequence)//7*7:]
        remaining = [p for p in pieces if p not in partial]
        assert row["mask"] == sum(1 << pieces.index(p) for p in remaining)
        assert row["draws"] == len(sequence)
        yield sequence

def futures(prefix, source, turn):
    state = 0x428ce57 + source*100 + turn
    for _ in range(4):
        sequence = prefix
        for _ in range(54):
            state = (state + 0x9e3779b97f4a7c15) & mask64
            z = ((state ^ (state >> 30)) * 0xbf58476d1ce4e5b9) & mask64
            z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & mask64
            partial = sequence[len(sequence)//7*7:]
            choices = [p for p in pieces if p not in partial]
            sequence += choices[((z ^ (z >> 31))*len(choices)) >> 64]
        check_bags(sequence)
        yield sequence[-60:]

def audit(source):
    raw = subprocess.check_output([bins/"astra_9l", str(seed("train",source)), "9","0","quick","base"])
    _, *turns, end = map(json.loads,raw.splitlines())
    histories = list(history(turns))
    requests, expected, streams = [], [], []
    for row in groups[source]:
        t = row["turn"]
        y = row["label"]
        assert all(turns[t][k] == v for k,v in y["public"].items() if k != "source")
        for stream, costs in zip(futures(histories[t],source,t),y["paired"],strict=True):
            requests.append(dict(public=y["public"],stream=[pieces.index(p) for p in stream],
                                 actions=[y["keys"][0],y["alternative"]]))
            expected.append(costs)
            streams.append(dict(source=source,turn=t,prefix=histories[t],extension=stream[6:],costs=costs))
    actual = subprocess.check_output([bins/"known_window","--audit-streams"],
            input=b"\n".join(json.dumps(r).encode() for r in requests))
    assert list(map(json.loads,actual.splitlines())) == expected, source
    return streams

if __name__ == "__main__":
    groups = {}
    for row in map(json.loads,gzip.open(data/"pairs-1000.jsonl.gz")):
        groups.setdefault(row["source"],[]).append(row)
    with ThreadPoolExecutor(4) as pool:
        streams = [s for group in pool.map(audit,groups) for s in group]
    assert len(streams)==4000
    (out/"streams.jsonl.gz").write_bytes(gzip.compress(b"".join(
        json.dumps(s).encode()+b"\n" for s in streams),mtime=0))
    print(len(groups),len(streams))

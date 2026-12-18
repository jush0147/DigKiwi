"""Run via extended.sh. Cross-check full secondary conversions and failures."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from draw import jobs, name
from pack import archive, split
from extended_physics import replay_game_jstris


def replay(turns, end):
    moves = [archive.as_move(t) for t in turns] + [dict(end, arm=end["strategy"])]
    data = b"\n".join(json.dumps(r).encode() for r in moves)
    result = replay_game_jstris(gzip.compress(data, compresslevel=1, mtime=0))
    assert not result["ignored_inputs"] and not result["mismatches"], result
    return result["pieces"]


if __name__ == "__main__":
    assert __debug__
    folder = Path(sys.argv[1])
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    hidden = json.loads((folder / "physics.json").read_bytes())["hidden_locks"]
    counts = Counter(ignored_inputs=0, mismatches=0)
    extra = []
    with ZipFile(folder / "games.zip") as z:
        for i, arm in jobs():
            f = name(i, arm)
            blob = z.read(f)
            if f not in hidden and json.loads(gzip.decompress(blob).splitlines()[-1])["status"] == "limit":
                continue
            turns, end, _ = split(blob, seeds[i], arm)
            notes = json.loads(gzip.decompress(z.read("path-" + f)))
            counts[end["status"]] += 1
            counts["original"] += replay(turns, end)
            counts["glide"] += replay(archive.rewrite(turns, notes), end)
            extra.append(f)
    (folder / "extended.json").write_text(json.dumps(dict(counts=counts, checked=extra), indent=2)+"\n")
    print(counts)

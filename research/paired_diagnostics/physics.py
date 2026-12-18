"""Regenerate host metadata and check the stored keys with separate physics."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from extended_physics import audit_tables, replay_game_jstris
from jstris_replay import simulator

from corpus import RESEARCH
from collect import check, selected

sys.path.append(str(RESEARCH/"release_02"))
from regression import as_move


def run(binary, folder):
    digest = hashlib.sha256(Path(simulator.__file__).read_bytes()).hexdigest()
    assert digest == "ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74"
    assert not any(audit_tables().values())
    counts = Counter(ignored_inputs=0, mismatches=0)
    with gzip.open(folder/"replays.jsonl.gz") as f:
        for r, replay in zip(selected(), map(json.loads, f), strict=True):
            check(r, replay)
            counts["prefixes"] += 1
            for s in replay["suffixes"]:
                moves = replay["prefix"]["moves"] + s["moves"]
                keys = json.dumps([m["keys"] for m in moves]).encode()
                state = json.loads(subprocess.check_output([binary, r["seed"], "--audit"], input=keys))
                assert state["cleared"] == s["cleared"] and state["topout"] == (s["status"]=="topout")
                for t, m in zip(state["turns"], moves, strict=True):
                    assert t["observation"] == m["observation"] and t["upper_161"] == m["upper_161"]
                    assert t["decision"]["inputs"] == m["keys"]
                game = [as_move(t) for t in state["turns"]]
                game.append({k:v for k,v in s.items() if k!="moves"} | {"seed":r["seed"]})
                raw = "\n".join(map(json.dumps, game)).encode()
                result = replay_game_jstris(gzip.compress(raw, compresslevel=1, mtime=0))
                assert not result["ignored_inputs"] and not result["mismatches"], result
                counts[s["status"]] += 1
                counts["locks_including_repeated_prefixes"] += result["pieces"]
    (folder/"physics.json").write_text(json.dumps(dict(counts=counts, simulator=digest),indent=2)+"\n")
    print(counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("folder", type=Path)
    run(**vars(parser.parse_args()))

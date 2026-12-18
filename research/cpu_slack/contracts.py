"""Fresh-process opening, repeated observations and strict API boundaries."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from archive import ARMS, check, name


def verify(folder, bins):
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    divergent = json.loads((folder / "physics.json").read_bytes())["rejected_first_kite_actions"]
    idx = int(next(iter(divergent)))
    transition = divergent[str(idx)]
    with ZipFile(folder / "games.zip") as z:
        for arm in ARMS:
            seed = seeds[idx]
            turns, end = check(z.read(name(idx, arm)), seed, arm)
            play = [bins / "digkiwi-play", "--seed", seed, "--strategy", arm,
                    "--limit", "161", "--trace"]
            rerun, result = check(gzip.compress(subprocess.check_output(play)), seed, arm)
            assert result == end
            assert [dict(m, wall_us=0) for m in turns] == [dict(m, wall_us=0) for m in rerun]
            order = [transition, 0, 160, transition-1, 1, transition, 0]
            obs = turns[0]["observation"]
            queries = [dict(obs, seed=seed), dict(obs, next=obs["next"]+["L"]),
                       dict(obs, deadline=[]), dict(obs, spawned=9)]
            queries.extend(turns[i]["observation"] for i in order)
            payload = "".join(json.dumps(q)+"\n" for q in queries).encode()
            cmd = [bins / "digkiwi-decide", "--strategy", arm]
            decisions = list(map(json.loads, subprocess.check_output(cmd, input=payload).splitlines()))
            assert [d["action"] for d in decisions[:4]] == ["error"]*4
            assert decisions[4:] == [turns[i]["decision"] for i in order]
            print(arm, seed, "all 161 actions reproduced, shuffled requests matched")


if __name__ == "__main__":
    assert __debug__
    verify(Path(sys.argv[1]), Path(sys.argv[2]).resolve())

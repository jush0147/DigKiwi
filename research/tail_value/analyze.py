"""Project the archive at lock 161. Reuse the unmodified CPU study clock and Gate."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from draw import SIZES, name
from pack import split, project
import report  # from cpu_slack via pack
from budget import needed
from clock_model import Clock


class Prefix:
    """In-memory view for the older, 161-lock trace reader. Preserve original bytes on disk."""
    def __init__(self, z, i, arm, seed):
        f = name(i, arm)
        turns, self.end, lines = split(z.read(f), seed, arm)
        notes = json.loads(gzip.decompress(z.read("path-" + f)))
        assert len(notes) == len(turns)
        prefix = project(turns, self.end)
        raw = (lines[:161] if len(turns) > 161 else lines) + [json.dumps(prefix).encode()]
        self.data = {f: b"\n".join(raw), "path-" + f: json.dumps(notes[:161]).encode()}

    def read(self, key):
        return gzip.compress(self.data[key], compresslevel=1, mtime=0)


def upper(n, hits):
    return None if hits else 1 - .05**(1/n)


def run(folder):
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    digest = json.loads((folder / "physics.json").read_bytes())["games_sha256"]
    assert sha256((folder / "games.zip").read_bytes()).hexdigest() == digest
    risk = report.rates()
    data = {a: [] for a in SIZES}
    records = []
    with ZipFile(folder / "games.zip") as z:
        for i, seed in enumerate(seeds):
            for arm, n in SIZES.items():
                if i >= n:
                    continue
                view = Prefix(z, i, arm, seed)
                game = report.load(view, i, arm, seed, risk)
                end = view.end
                game["row"].update(status175=end["status"], locks175=end["pieces"],
                    digs175=end["cleared"], finish175=int(end["status"] == "finish"))
                records.append(game["row"])
                data[arm].append(game)
            if i % 50 == 0:
                print(i, flush=True)
    report.save_csv(folder / "paired.csv", records)
    summary = dict(arms={}, clocks={})
    for arm, games in data.items():
        n = len(games)
        assert n == SIZES[arm]
        result = report.analyze_arm(games, data["kite"][:n])
        result.update(n=n, upper95_if_zero=upper(n, result["hits"]),
                      finishes175=sum(g["row"]["finish175"] for g in games))
        summary["arms"][arm] = result
    # Supplementary cost of reserving a whole second path after a safe stop.
    for arm, games in data.items():
        # A truncated second game with a static error is unavailable in every
        # scenario. needed() explicitly counts that pair and gives it no credit.
        if all((g["status"] == "limit" and len(g["moves"]) == 161) or
               (g["i"] % 2 == 1 and any(m[9] for m in g["moves"])) for g in games):
            summary["arms"][arm]["budget"] = {
                k: needed(games, rule, Clock(seconds=600, **opts))
                for k, rule, opts in [
                    ("no_stop", "play", {}), ("bound", "bound", {}), ("gate", "gate", {}),
                    ("slow_cpu", "gate", dict(speed=5.4)), ("fast_cpu", "gate", dict(speed=1.23)),
                    ("faster_keys", "gate", dict(key=52.41)), ("2pps", "gate", dict(pps=2))
                ]}
    # Time accounting only. Interleave two archived policies in draw order,
    # with no peek at either game to choose the pairing.
    summary["mixed_cost"] = {}
    for first, second in [("kite","wide"), ("wide","kite")]:
        games = [data[first if i%2 == 0 else second][i] for i in range(SIZES["kite"])]
        summary["mixed_cost"][first+"-"+second] = needed(games, "gate", Clock(seconds=600))
    detailed = []
    for scenario in ("main", "2pps", "five_minutes", "slow_cpu", "fast_cpu", "slow_input",
                     "30s_setup", "original_paths", "uncensored_time"):
        clock = Clock(seconds=600) if scenario == "uncensored_time" else report.CLOCKS[scenario]
        stats = {}
        for arm, games in data.items():
            stats[arm] = {}
            for rule in ("play", "gate"):
                groups, row = report.windows(games, rule, clock)
                row.update(upper95_if_zero=upper(row["sessions"], row["hits"]))
                stats[arm][rule] = row
                if scenario == "main":
                    for i, group in enumerate(groups):
                        for x in group:
                            detailed.append(dict(arm=arm, rule=rule, session=i, **x))
        summary["clocks"][scenario] = stats
    report.save_csv(folder / "sessions.csv", detailed)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2)+"\n")


if __name__ == "__main__":
    assert __debug__
    run(Path(sys.argv[1]))

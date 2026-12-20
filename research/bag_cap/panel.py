"""Make local-only inputs. No account, game ID, seed, future draws or deadline in a query."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import zipfile

OUT = Path("target/bag_cap")


def unpack(rows, group, end, startup=0):
    turns = []
    for row in rows:
        if row["event"] == "request":
            turns.append(dict(obs=row["observation"], ms=row["ms"]))
        if row["event"] == "decision":
            decision = row["decision"]
            if decision["action"] == "play":
                turns[-1]["play"] = [decision[k] for k in ("piece", "row", "column", "rotation")]
                turns[-1]["swap"] = "Hold" in decision["inputs"]
    if any(t["obs"]["locked"] != i or (i and t["ms"] <= turns[i-1]["ms"])
           for i, t in enumerate(turns)):
        return None
    if len(turns) != end + int(group.startswith("live-")):
        return None
    return dict(group=group, end=end, turns=turns, startup=startup)


def local(folder):
    if not folder.is_dir():
        raise ValueError("Expected an existing local JSONL log directory")
    counts = Counter()
    for path in sorted(folder.glob("*.jsonl")):
        with path.open("rb") as f:
            try:
                meta = json.loads(f.readline())
                if (meta.get("offline") is not False or meta.get("bound") != 166 or
                    meta.get("pps") != 4 or meta.get("strategy") not in ("wide_v2", "convert", "wide")):
                    continue
                rows = [json.loads(l) for l in f if any(key in l for key in
                        (b'"event":"request"', b'"event":"decision"', b'"event":"game"', b'"event":"start"'))]
            except ValueError:
                counts["parse"] += 1
                continue
        end = [r for r in rows if r["event"] == "game"]
        if len(end) != 1 or end[0]["status"] != "bound":
            counts["no_confirmed_bound"] += 1
            continue
        game = unpack(rows, "live-" + meta["strategy"], end[0]["locked"])
        if not game or "play" in game["turns"][-1] or any("play" not in t for t in game["turns"][:-1]):
            counts["incomplete"] += 1
            continue
        game["startup"] = game["turns"][0]["ms"] - meta["ms"]
        counts[game["group"]] += 1
        yield game
    print(dict(counts), file=sys.stderr)


def archive():
    with zipfile.ZipFile("research/neon_baseline/results/corrected.zip") as z:
        paths = sorted(n for n in z.namelist() if n.startswith("corrected-"))
        assert len(paths) == 900
        for path in paths:
            *records, meta = map(json.loads, gzip.decompress(z.read(path)).splitlines())
            assert meta["status"] == "limit" and meta["pieces"] == len(records) == 161
            turns = []
            for r in records:
                o = dict(current=r["cur"], hold=r["hold"], next=r["q"], rows=r["rows"],
                         garbage_rows=r["g"], remaining=r["remaining"], locked=r["turn"])
                turns.append(dict(obs=o, ms=0, play=r["selected"][:4], swap=r["selected"][4]))
            yield dict(group="archive-" + meta["arm"], end=len(turns), turns=turns, startup=0)


def public():
    paths=sorted(OUT.glob("*.jsonl.gz"))
    assert len(paths)==130
    for path in paths:
        rows = [json.loads(l) for l in gzip.open(path, "rb")]
        meta = rows.pop()
        assert meta["status"] == "finish" and len(rows) == meta["pieces"]
        group = ("fixture-" if int(meta["seed"]) in (13561664937333871548, 8927141098130747419)
                 else "sim-") + meta["strategy"]
        turns = [dict(obs=r["observation"], ms=0,
                      play=[r["decision"][k] for k in ("piece", "row", "column", "rotation")],
                      swap="Hold" in r["decision"]["inputs"]) for r in rows]
        yield dict(group=group, end=len(rows), turns=turns, startup=0)
    for name, end in [("flux-2pps", 159), ("field-100l", 195)]:
        rows = [json.loads(l) for l in Path(f"deploy/evidence/{name}.jsonl").read_bytes().splitlines()]
        game = unpack(rows, "fixture-" + name, end)
        assert game
        yield game


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["local", "public", "archive"])
    ap.add_argument("--logs", type=Path, default=Path("deploy/local"))
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / (args.kind + ".jsonl")).open("w") as f:
        inputs = {"local":lambda:local(args.logs), "public":public, "archive":archive}
        for game in inputs[args.kind]():
            f.write(json.dumps(game, separators=(",", ":")) + "\n")

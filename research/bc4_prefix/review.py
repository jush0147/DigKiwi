"""Offline accounting, independent seed membership and replay. Run from repo root."""
from collections import Counter, defaultdict
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import struct
import sys
import zipfile

import study
from study import DIR, FLUX, SIZE, digest

# Reuse the existing Python SRS implementation and O-supply calculation,
# independent of Rust. No Flux score gates apply to the BC-4 traces.
sys.path.insert(0, str(FLUX.parent))
from verify import COLORS, FULL, lock, upper

FREEZE = "5e49b4fdd2320e12c8fc89244c03d29df725f708"
TURNS = [0, 6, 14, 30, 56, 88]
KEEPS = [24, 12, 6, 3, 2, 1]


def read(folder, name):
    return json.loads((folder / name).read_bytes())


def decompressed(folder, name, sha):
    raw = gzip.decompress((folder / name).read_bytes())
    assert digest(raw) == sha
    return raw


def divided(value, n):
    return (-1 if value < 0 else 1) * (abs(value)//n)


def score_panel(panel):
    if not panel:
        return
    live = list(range(len(panel)))
    cut = {}
    for n, threshold in [(4, 120), (8, 60), (16, None)]:
        scores = {}
        for i in live:
            v = panel[i]["scores"][:n]
            assert len(v) == n
            k = n // 4
            worst = divided(sum(sorted(v, reverse=True)[:k]), k)
            scores[i] = divided(3*divided(sum(v), n)+worst, 4)
        if threshold and len(live) > 1:
            best = min(scores.values())
            for i in list(live):
                gap = scores[i] - best
                if gap > threshold:
                    cut[i] = (n, gap)
                    live.remove(i)
            if len(live) == 1:
                break
    for i in live:
        r = panel[i]
        assert not r["dropped"] and len(r["scores"]) == n and r["ranking"] == scores[i]
    worst = max(scores[i] for i in live)
    for i, (length, gap) in cut.items():
        r = panel[i]
        assert r["dropped"] and len(r["scores"]) == length
        assert r["ranking"] == worst + 1000000 + (16-length)*100000 + min(gap, 99999)


def replay(raw, seed, cap, prefix=()):
    head, *records, end = map(json.loads, raw.splitlines())
    assert head == dict(audit=False, cache="on", limit=cap, panel="margin",
                        policy="bc4-h10-b36-m-v1", seed=str(seed), source="uniform")
    board, g, rem, new = [0]*20, 0, 100, 9
    known, hold, mask, draws = [], None, 127, 0
    locks = holds = 0
    first_exclusion = None
    last_hole = None
    for event in records:
        r = event.get("stop", event)
        assert r["turn"] == locks and r["remaining"] == rem and r["hold"] == hold
        assert not any(c != " " for c in r["deadline"])
        visible = [r["cur"]] + r["q"]
        assert len(visible) == 6 and visible[:len(known)] == known
        for c in visible[len(known):]:
            bit = 1 << COLORS.index(c)
            assert mask & bit
            mask = (mask ^ bit) or 127
            draws += 1
        assert r["mask"] == mask and r["draws"] == draws
        if new:
            assert not any(board[-new:])
            for row in reversed(r["rows"][:new]):
                assert 0 <= row < FULL and row.bit_count() == 9 and row != last_hole
                last_hole = row
            board = r["rows"][:new] + board[:-new]
        g += new
        assert 1 <= g <= min(rem, 9) and r["g"] == g and r["rows"] == board
        assert r["spawned"] == 100 - rem + g
        if locks <= 161:
            bound = upper(161-locks, hold, visible, mask)
            if bound < rem and first_exclusion is None:
                first_exclusion = [locks, 100-rem]
            if cap:
                assert r["non_o_upper"] == bound
                if "stop" in event:
                    assert event == records[-1] and bound < rem and end["status"] == "excluded"
                    break
                assert bound >= rem
        assert "stop" not in event and not any(s[0] == "flux" for s in r["profile"]["stages"])
        panel, selected = r["panel"]
        score_panel(panel)
        if panel:
            pick = next(x for x in panel if x["root"] == selected)
            assert pick["action"] == r["selected"][:5]
        if locks < len(prefix):
            world = min((p["ranking"] for p in panel), default=r["selected"][5])
            assert prefix[locks][1:] == [locks, 100-rem, world, r["selected"][5], r["nodes"], r["path"]]
        keys = r["path"][1:-1].split(", ") if r["path"] != "[]" else []
        swap = keys[:1] == ["Hold"]
        assert r["selected"][4] == swap
        piece, *known = visible
        if swap:
            holds += 1
            hold, piece = piece, hold or known.pop(0)
            keys.pop(0)
        assert "Hold" not in keys and "HD" not in keys
        lock(board, piece, keys, r["selected"])
        dug, lines = board[:g].count(FULL), board.count(FULL)
        assert dug <= 1 and (piece != "O" or not dug)
        board = [x for x in board if x != FULL] + [0]*lines
        g -= dug
        rem -= dug
        new = min(rem-g, 9-g if not lines else int(dug and g < 3))
        locks += 1
    assert end["pieces"] == locks and end["cleared"] == 100-rem and len(prefix) <= locks
    if end["status"] == "excluded":
        assert cap and "stop" in records[-1] and first_exclusion == [locks, 100-rem]
    else:
        assert end["status"] == "finish" and rem == 0 and (not cap or locks <= cap)
        assert (locks <= 161) == (first_exclusion is None)
    return dict(holds=holds, first_exclusion=first_exclusion, verified=locks,
                dug_at_6=100-records[6]["remaining"] if locks > 6 else None)


def check_openings(folder, archive, redo=False):
    import numpy as np
    key = bytes.fromhex(json.loads(archive.read("draw.json"))["key"])
    control = hashlib.shake_256(b"flux-v1/-1/0/" + key).digest(64*8)
    seeds = np.empty(33554496, dtype="<u8")
    seeds[-64:] = np.frombuffer(control, dtype="<u8")
    controls = [str(s) for s in seeds[-64:]]
    assert controls == [g["seed"] for g in json.loads(archive.read("blind.json"))["games"]]
    active = {}
    flux = []
    costs = []
    wall = []
    for b in range(1024):
        report = json.loads(archive.read(f"{b:04}.json"))
        assert report["batch"] == b and len(report["panels"]) == 4
        costs.append(report["cpu_s"])
        wall.append(report["wall_s"])
        flux.extend(report["games"])
        for j, p in enumerate(report["panels"]):
            data = hashlib.shake_256(f"flux-v1/{b}/{j}/".encode() + key).digest(65536)
            assert digest(data) == p["sha256"]
            offset = (4*b+j)*8192
            seeds[offset:offset+8192] = np.frombuffer(data, dtype="<u8")
    assert len(flux) == 245 and len(set(g["seed"] for g in flux)) == 245
    wanted = {int(g["seed"]) for g in flux}
    eligible = []
    opens = []
    extra = 0
    for b in range(256):
        m = read(folder, f"open-{b:03}.json")
        a = seeds[b*SIZE:(b+1)*SIZE]
        assert (m["block"], m["n"], m["input_sha256"]) == (b, SIZE, digest(a.tobytes()))
        blob = decompressed(folder, f"open-{b:03}.gz", m["rank_sha256"])
        if redo:
            result, charge = study.execute([study.OPEN], a.tobytes())
            extra += charge["cpu_s"]
            assert result == blob
        n, ranked = json.loads(blob)
        assert n == SIZE and len(ranked) == m["eligible"] and ranked == sorted(ranked)
        assert len({i for _,i,_ in ranked}) == len(ranked)
        assert ranked[0] == [m["score"], m["index"], m["paths"]]
        assert str(a[m["index"]]) == m["seed"]
        for rank, (score, i, paths) in enumerate(ranked, 1):
            assert 0 <= i < n and paths > 0
            s = int(a[i])
            if s in wanted:
                active[str(s)] = dict(block=b, score=score, rank=rank)
        opens.append(m)
        eligible.append(len(ranked))
    seeds.sort()
    assert (seeds[:-1] != seeds[1:]).all()
    dev = np.frombuffer(hashlib.shake_256(b"bc4-prefix-development").digest(8*1048576), dtype="<u8")
    dev = np.append(dev, np.uint64(1234567))
    loc = np.searchsorted(seeds, dev).clip(max=len(seeds)-1)
    assert not (seeds[loc] == dev).any()
    blind_report = json.loads(archive.read("blind.json"))
    assert all(g["status"] == "excluded" for g in blind_report["games"])
    overlap = wanted.intersection(int(o["seed"]) for o in opens)
    assert len(overlap) == sum(x["rank"] == 1 for x in active.values())
    info = dict(n=sum(m["n"] for m in opens), eligible=sum(eligible),
                open_cpu_s=sum(m["cpu_s"] for m in opens), lowest=min(m["score"] for m in opens),
                highest=max(m["score"] for m in opens), flux_selected_eligible=active,
                flux_selected_overlap=len(overlap), flux_cpu_s=sum(costs), flux_wall_s=sum(wall),
                flux_unfiltered_cpu_s=blind_report["cpu_s"], distinct=len(seeds), dev_overlap=0)
    if redo:
        print("Opening reproduction CPU seconds", extra, file=sys.stderr)
    return opens, controls, flux, info


def bracket(folder, lane, seats):
    report = read(folder, f"gate-{lane}.json")
    assert report["lane"] == lane and len(seats) == 64
    raw = decompressed(folder, f"gate-{lane}.gz", report["sha256"])
    traces = defaultdict(list)
    gates = []
    progress = []
    live = list(range(64))
    decisions = []
    for item in map(json.loads, raw.splitlines()):
        if isinstance(item, list):
            i, turn, dug, world, rating, nodes, keys = item
            assert i in live and turn == len(traces[i]) and nodes > 0
            previous = traces[i][-1][2] if turn else 0
            assert previous <= dug <= previous + int(turn > 0)
            assert keys.startswith("[") and keys.endswith("]")
            traces[i].append(item)
            decisions.append(i)
        else:
            k = len(gates)
            t = TURNS[k]
            length = t-TURNS[k-1] if k else 1
            assert item["gate"] == t and item["keep"] == KEEPS[k]
            assert decisions == [i for i in live for _ in range(length)]
            assert all(len(traces[i]) == t+1 for i in live)
            order = sorted(live, key=lambda i: (traces[i][t][3]-35*traces[i][t][2], i))
            assert order == item["order"]
            progress.append([traces[i][t][2] for i in order])
            gates.append(item)
            live = order[:KEEPS[k]]
            decisions.clear()
    assert not decisions and len(gates) == len(TURNS) and report["gates"] == gates
    ids = gates[-1]["order"]
    assert report["finalists"] == [seats[i]["seed"] for i in ids]
    assert sum(len(x) for x in traces.values()) == 542
    return report, progress, [traces[i] for i in ids]


def metrics(games, n, cpu):
    assert n > 0 and cpu > 0
    finishes = [g["pieces"] for g in games if g["status"] == "finish"]
    info = dict(openings=n, runner=len(games), cpu_s=cpu, cpu_h=cpu/3600,
                openings_per_h=n*3600/cpu, best=min(finishes, default=None),
                status=dict(Counter(g["status"] for g in games)))
    for k in [161, 159]:
        hits = sum(p <= k for p in finishes)
        info[f"le{k}"] = dict(hits=hits, per_million=1e6*hits/n, per_cpu_hour=3600*hits/cpu)
    return info


def controls_postmortem(controls, executable):
    # Replay the observation-only filter. A geometric miss guarantees
    # rejection, but a geometric hit alone would not guarantee promotion.
    data = struct.pack("<64Q", *map(int, controls))
    raw, cost = study.execute([executable], data)
    n, ranked = json.loads(raw)
    assert n == 64
    print("Controls re-screen CPU seconds", cost["cpu_s"], file=sys.stderr)
    return dict(n=n, candidates=ranked, input_sha256=digest(data))


def verify(folder, redo=False):
    manifest = read(folder, "manifest.json")
    assert manifest["commit"] == FREEZE and manifest["archive"] == study.ARCHIVE
    assert digest((FLUX / "study.zip").read_bytes()) == study.ARCHIVE
    assert manifest["binaries"] == {Path(path).name:sha for sha,path in (
        l.split() for l in (DIR / "calibration/binaries.sha256").read_text().splitlines()[1:])}
    close = read(folder, "closed.json")
    elapsed = (datetime.fromisoformat(close["end"])-datetime.fromisoformat(manifest["start"])).total_seconds()
    with zipfile.ZipFile(FLUX / "study.zip") as z:
        opens, controls, flux, info = check_openings(folder, z, redo)
        flux_blind = json.loads(z.read("blind.json"))["games"]
        flux_starts = {}
        for s in controls:
            rows = gzip.decompress(z.read(f"{s}.jsonl.gz")).splitlines()
            flux_starts[s] = json.loads(rows[1])
    screening = read(DIR / "evidence", "control_screen.json")
    assert screening["input_sha256"] == digest(struct.pack("<64Q", *map(int,controls)))
    if redo:
        assert controls_postmortem(controls, study.OPEN) == screening
    brackets = [bracket(folder, k, opens[k::4]) for k in range(4)]
    groups = {}
    for j, group in enumerate(("final", "audit", "blind")):
        games = []
        for i in range(64 if group == "blind" else 4):
            m = read(folder, f"{group}-{i:02}.json")
            raw = decompressed(folder, f"{group}-{i:02}.gz", m["sha256"])
            if group == "blind":
                seed = controls[i]
                prefix = ()
                opening = json.loads(raw.splitlines()[1])
                for field in ("cur", "q", "hold", "rows", "mask", "remaining", "g", "draws"):
                    assert opening[field] == flux_starts[seed][field]
            else:
                report, _, traces = brackets[i]
                seed = report["finalists"][j]
                prefix = traces[j]
            assert (m["seed"], m["group"], m["index"]) == (seed, group, i)
            end = json.loads(raw.splitlines()[-1])
            assert all(m[k] == end[k] for k in ("status", "cleared", "pieces", "cpu_us"))
            assert m["cpu_s"] + 0.01 >= end["cpu_us"]/1e6
            result = replay(raw, seed, None if group == "final" else 161, prefix)
            games.append(dict(**m, **result))
        groups[group] = games
    assert len(set(g["seed"] for gs in groups.values() for g in gs)) == 72
    gates = []
    for k, (t, keep) in enumerate(zip(TURNS, KEEPS)):
        ds = [p for _, progress, _ in brackets for p in progress[k]]
        cost = sum(r["gates"][k]["cpu_us"] for r, _, _ in brackets)/1e6
        gates.append(dict(turn=t, evaluated=len(ds), kept=keep*4, cpu_s=cost,
                          digs=[min(ds), statistics.median(ds), max(ds)], histogram=dict(sorted(Counter(ds).items()))))
    costs = {name:sum(g["cpu_s"] for g in games) for name,games in groups.items()}
    costs["gates"] = sum(r["cpu_s"] for r,_,_ in brackets)
    costs["open"] = info["open_cpu_s"]
    hunt = costs["open"] + costs["gates"] + costs["final"]
    overall = hunt + costs["blind"]
    fcost = info["flux_cpu_s"] + info["flux_unfiltered_cpu_s"]
    matched = {}
    for name, a, b in [("blind", groups["blind"], flux_blind), ("screen", groups["final"], flux)]:
        matched[name] = {}
        for k in (161, 159):
            x, y = [{g["seed"] for g in gs if g["status"] == "finish" and g["pieces"] <= k}
                    for gs in (a, b)]
            matched[name][k] = dict(both=len(x & y), bc4_only=len(x-y), flux_only=len(y-x))
    # Paired 161-mode outcomes and stopping points, never impute full finishes.
    assert all(g["seed"] == f["seed"] for g,f in zip(groups["blind"], flux_blind))
    stops = {}
    for name, runs in [("bc4", groups["blind"]), ("flux", flux_blind)]:
        pieces = [r["pieces"] for r in runs if r["status"] == "excluded"]
        if pieces:
            stops[name] = [min(pieces), statistics.median(pieces), max(pieces)]
    diffs = [b["pieces"]-f["pieces"] for b,f in zip(groups["blind"], flux_blind)
             if b["status"] == f["status"] == "excluded"]
    if diffs:
        stops["paired"] = dict(bc4_later=sum(d>0 for d in diffs), same=diffs.count(0),
                               flux_later=sum(d<0 for d in diffs), median=statistics.median(diffs))
    return dict(wall_s=elapsed, cpu=costs, opening=info, gates=gates, blind_stops=stops,
                bc4=dict(screen=metrics(groups["final"], info["n"], hunt),
                         blind=metrics(groups["blind"], len(controls), costs["blind"]),
                         total=metrics(groups["final"]+groups["blind"], info["distinct"], overall)),
                flux=dict(screen=metrics(flux, info["n"], info["flux_cpu_s"]),
                          blind=metrics(flux_blind, len(controls), info["flux_unfiltered_cpu_s"]),
                          total=metrics(flux+flux_blind, info["distinct"], fcost)),
                paired=matched, locks=sum(g["verified"] for gs in groups.values() for g in gs),
                games=groups)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    source = Path(sys.argv[1])
    repeat = "--rerun-opening" in sys.argv[2:]
    if source.is_dir():
        data = verify(source, repeat)
    else:
        with zipfile.ZipFile(source) as archive:
            data = verify(zipfile.Path(archive), repeat)
    print(json.dumps(data, indent=2))

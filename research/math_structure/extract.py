#!/usr/bin/env python3
"""Extract piece streams, 100-hole streams, and per-lock summaries from gzipped traces.
Supports both `digkiwi-play --trace` and `neon_baseline` trace formats.
Verifies cross-policy stream invariance between flux and bc4 on all seeds.
"""
import gzip
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
SEEDS_FILE = DATA / "seeds.txt"
NEON_159 = BASE.parents[1] / "research" / "neon_baseline" / "results" / "15818451016100473251.jsonl.gz"


def hole_of_row(mask: int) -> int:
    empties = [c for c in range(10) if ((mask >> c) & 1) == 0]
    assert len(empties) == 1, f"Garbage row {mask:#012b} does not have exactly 1 hole: {empties}"
    return empties[0]


def normalize_trace(path: Path):
    """Return (meta, turns, summary) with uniform turn dict schema."""
    turns = []
    summary = None
    meta = None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if "observation" in obj:
                # digkiwi-play --trace format
                obs = obj["observation"]
                dec = obj["decision"]
                piece = dec.get("piece") if dec.get("action") == "play" else None
                used_hold = (
                    dec.get("action") == "play"
                    and len(dec.get("inputs", [])) > 0
                    and dec["inputs"][0] == "Hold"
                )
                turns.append({
                    "turn": obs["locked"],
                    "cur": obs["current"],
                    "hold": obs["hold"],
                    "next": obs["next"],
                    "g": obs["garbage_rows"],
                    "remaining": obs["remaining"],
                    "rows": obs["rows"],
                    "spawned": obj["spawned"],
                    "deadline": obj.get("deadline", [" "] * 10),
                    "upper_161": obj.get("upper_161"),
                    "wall_us": obj.get("wall_us", 0),
                    "piece": piece,
                    "used_hold": used_hold,
                    "placement": (
                        [dec["piece"], dec["row"], dec["column"], dec["rotation"]]
                        if piece is not None else None
                    ),
                })
            elif "cur" in obj and "q" in obj:
                # neon_baseline format
                sel = obj["selected"]
                turns.append({
                    "turn": obj["turn"],
                    "cur": obj["cur"],
                    "hold": obj["hold"],
                    "next": obj["q"],
                    "g": obj["g"],
                    "remaining": obj["remaining"],
                    "rows": obj["rows"],
                    "spawned": obj["spawned"],
                    "deadline": obj.get("deadline", [" "] * 10),
                    "upper_161": None,
                    "wall_us": 0,
                    "piece": sel[0],
                    "used_hold": bool(sel[4]),
                    "placement": [sel[0], sel[1], sel[2], sel[3]],
                })
            elif "status" in obj:
                summary = obj
            elif "policy" in obj:
                meta = obj
    assert summary is not None, f"Missing summary in {path}"
    return meta, turns, summary


def extract_streams(turns, summary):
    assert len(turns) > 0
    t0 = turns[0]
    assert t0["hold"] is None, f"Expected empty hold at turn 0, got {t0['hold']}"
    assert t0["remaining"] == 100
    assert t0["spawned"] == t0["g"]

    # Piece stream
    stream = [t0["cur"]] + list(t0["next"])
    # Hole stream (in order of appearance from top of initial garbage down, then refilled rows)
    holes = [hole_of_row(t0["rows"][t0["g"] - 1 - k]) for k in range(t0["g"])]
    assert len(holes) == t0["spawned"]

    prev = t0
    for cur in turns[1:]:
        # Piece stream consistency
        delta_hold = (1 if cur["hold"] is not None else 0) - (1 if prev["hold"] is not None else 0)
        assert delta_hold in (0, 1), f"Invalid hold transition at turn {cur['turn']}"
        if delta_hold == 1:
            # Empty hold used: consumed 2 pieces
            assert cur["next"][:3] == prev["next"][2:5], f"Queue mismatch (hold) at turn {cur['turn']}"
            assert cur["cur"] == prev["next"][1], f"Cur mismatch (hold) at turn {cur['turn']}"
            stream.extend(cur["next"][3:5])
        else:
            # Consumed 1 piece
            assert cur["next"][:4] == prev["next"][1:5], f"Queue mismatch at turn {cur['turn']}"
            if prev["used_hold"]:
                assert cur["hold"] == prev["cur"]
            else:
                assert cur["hold"] == prev["hold"]
            stream.append(cur["next"][4])

        # Hole stream consistency & extraction
        dug = prev["remaining"] - cur["remaining"]
        assert dug in (0, 1), f"Expected dug in {{0,1}}, got {dug} at turn {cur['turn']}"
        new_rows = cur["spawned"] - prev["spawned"]
        assert new_rows >= 0
        # Verify garbage row count equation
        assert cur["g"] == prev["g"] - dug + new_rows, (
            f"g mismatch at turn {cur['turn']}: {cur['g']} != {prev['g']} - {dug} + {new_rows}"
        )
        # Verify surviving garbage rows match previously recorded holes
        cleared_so_far = 100 - cur["remaining"]
        for i in range(new_rows, cur["g"]):
            h_obs = hole_of_row(cur["rows"][i])
            h_idx = cleared_so_far + (cur["g"] - 1 - i)
            assert h_obs == holes[h_idx], (
                f"Hole mismatch at turn {cur['turn']} row {i}: obs={h_obs} expected={holes[h_idx]} idx={h_idx}"
            )
        # Append newly spawned garbage rows (earliest spawned is highest among rows[0..new_rows])
        for k in range(new_rows - 1, -1, -1):
            holes.append(hole_of_row(cur["rows"][k]))
        assert len(holes) == cur["spawned"]
        prev = cur

    # Check if game finished and all 100 holes were observed
    if summary.get("status") == "finish":
        assert prev["remaining"] == prev["g"], (
            f"Last turn before finish: remaining={prev['remaining']} g={prev['g']}"
        )
        assert len(holes) == 100, f"Expected 100 holes, got {len(holes)}"

    return "".join(stream), "".join(str(h) for h in holes)


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    records = {}
    counts_by_strat = {"flux": 0, "kite": 0, "bc4": 0}
    paired_checked = 0
    for seed in seeds:
        rec = {"seed": seed}
        for strat in ("flux", "kite", "bc4"):
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, summary = normalize_trace(p)
            assert summary["status"] == "finish", f"{strat} {seed} status={summary['status']}"
            pieces, holes = extract_streams(turns, summary)
            counts_by_strat[strat] += 1
            rec[strat] = {
                "pieces": pieces,
                "holes": holes,
                "N": summary["pieces"],
                "upper_161_turn0": turns[0]["upper_161"],
                "wall_ms_total": round(sum(t["wall_us"] for t in turns) / 1000.0, 2),
            }
        present = [s for s in ("flux", "kite", "bc4") if s in rec]
        if len(present) >= 2:
            paired_checked += 1
            ref_s = present[0]
            ref_p = rec[ref_s]["pieces"]
            ref_h = rec[ref_s]["holes"]
            for s in present[1:]:
                p_s = rec[s]["pieces"]
                m = min(len(ref_p), len(p_s))
                assert ref_p[:m] == p_s[:m], f"Piece stream mismatch on seed {seed}: {ref_s} vs {s}"
                assert ref_h == rec[s]["holes"], f"Hole stream mismatch on seed {seed}: {ref_s} vs {s}"
        if "flux" in rec:
            rec["pieces"] = rec["flux"]["pieces"]
            rec["holes"] = rec["flux"]["holes"]
            rec["flux_N"] = rec["flux"]["N"]
            rec["upper_161_turn0"] = rec["flux"]["upper_161_turn0"]
            rec["kite_N"] = rec["kite"]["N"] if "kite" in rec else None
            rec["bc4_N"] = rec["bc4"]["N"] if "bc4" in rec else None
            records[seed] = rec

    # Include neon 159-piece game
    neon_info = None
    if NEON_159.exists():
        meta, turns, summary = normalize_trace(NEON_159)
        pieces, holes = extract_streams(turns, summary)
        neon_info = {
            "seed": str(meta["seed"]),
            "source": meta.get("source", "uniform"),
            "pieces": pieces,
            "holes": holes,
            "N": summary["pieces"],
            "cpu_ms": round(summary.get("cpu_us", 0) / 1000.0, 2),
        }

    out_json = DATA / "streams.json"
    out_json.write_text(json.dumps({
        "counts_by_strategy": counts_by_strat,
        "paired_seeds_cross_verified": paired_checked,
        "seeds_with_flux": len(records),
        "games": records,
        "neon_159": neon_info,
    }, indent=2) + "\n")

    # Also write plain-text input for w1.rs: label pieces holes (flux streams)
    w1_in = DATA / "w1_input.txt"
    lines = []
    for seed in seeds:
        if seed in records:
            r = records[seed]
            lines.append(f"{seed} {r['pieces']} {r['holes']}")
    if neon_info:
        lines.append(f"neon159_{neon_info['seed']} {neon_info['pieces']} {neon_info['holes']}")
    w1_in.write_text("\n".join(lines) + "\n")

    print(f"Counts: {counts_by_strat}; cross-verified paired seeds: {paired_checked}; neon_159={neon_info is not None}")
    for strat in ("flux", "kite", "bc4"):
        vals = [r[f"{strat}_N"] for r in records.values() if r.get(f"{strat}_N") is not None]
        if vals:
            print(f"{strat:4s}_N (n={len(vals):2d}): mean={sum(vals)/len(vals):.3f} min={min(vals)} max={max(vals)}")
    for seed, r in records.items():
        h = r["holes"]
        assert len(h) == 100 and all(h[i] != h[i + 1] for i in range(99))
    if records:
        print(f"All {len(records)} flux hole streams verified: len=100, adjacent holes distinct.")


if __name__ == "__main__":
    main()

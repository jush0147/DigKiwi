"""Check the release binaries against the original weights and audited fixtures."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
NEON = ROOT / "research/neon_baseline/results"
WIN = "15818451016100473251"
PB = ROOT / "benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json"
MODELS = {
    "spatial_bc4.txt": "d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
    "flux.txt": "df0ebc5053ce65c6a0d216d006d0b716f8a058d69087ec3cb98ecba3ebdd7776",
}


def decode(blob):
    return list(map(json.loads, blob.splitlines()))


def as_move(turn):
    """Project the production schema onto the independent auditor's schema."""
    obs = turn["observation"]
    d = turn["decision"]
    keys = d["inputs"]
    assert d["action"] == "play" and keys[-1] == "HD" and keys.count("HD") == 1
    assert keys.count("Hold") == int(keys[0] == "Hold")
    return dict(turn=obs["locked"], remaining=obs["remaining"], g=obs["garbage_rows"],
                cur=obs["current"], hold=obs["hold"], q=obs["next"], rows=obs["rows"],
                draws=6 + obs["locked"] + int(obs["hold"] is not None),
                mask=turn["mask"], non_o_upper=turn["upper_161"], deadline=turn["deadline"],
                spawned=turn["spawned"], wall_us=turn["wall_us"], inputs=len(keys),
                path="[" + ", ".join(keys[:-1]) + "]",
                selected=[d["piece"], d["row"], d["column"], d["rotation"], keys[0] == "Hold"])


def compare_trace(play, expected, seed, arm, uniform=False):
    *old, end = expected
    cmd = [play, "--seed", seed, "--strategy", arm, "--trace", "--limit", "161"]
    if uniform:
        cmd.extend(["--uniform", "--bound", "161"])
    *actual, result = decode(subprocess.check_output(cmd))
    assert len(old) == len(actual) == result["pieces"]
    assert result["strategy"] == arm and result["seed"] == seed
    for key in ("pieces", "cleared", "status"):
        assert result[key] == end[key], (seed, key)
    for saved, turn in zip(old, actual):
        for k, value in as_move(turn).items():
            if k == "wall_us" or (uniform and k == "inputs"):
                continue
            ref = saved[k][:5] if k == "selected" else saved[k]
            assert ref == value, (arm, seed, saved["turn"], k, ref, value)
    print(arm, seed, result["status"], len(old), "locks, all paths and boards matched")
    return actual


def check_batch(binaries):
    """The documented resume and aggregate commands must accept v0.1 records."""
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        games = base / "games.jsonl"
        manifest = base / "manifest.json"
        row = json.dumps(json.loads(PB.read_bytes())["record"]) + "\n"
        games.write_text(row)
        subprocess.run([binaries / "digkiwi", "--seed-start", "102015", "--seed-end", "102015",
                        "--output", games, "--manifest", manifest, "--resume", "--threads", "1"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL, timeout=30)
        assert games.read_text() == row
        assert json.loads(manifest.read_bytes())["skipped_resume_count"] == 1
        aggregate = ROOT / "scripts/mass_legal/aggregate.py"
        for flag in ("--inputs", "--input-glob"):
            out = base / flag
            subprocess.run([sys.executable, "-B", aggregate, flag, games, "--out-json", out,
                            "--out-md", out.with_suffix(".md")], check=True, stdout=subprocess.DEVNULL)
            result = json.loads(out.read_bytes())["overall"]
            assert result["completed_100l"] == 1 and result["min_pieces"] == 168
        assert (base / "--inputs").read_bytes() == (base / "--input-glob").read_bytes()


def check(binaries, legacy=None):
    for name, sha in MODELS.items():
        assert hashlib.sha256((ROOT / "models" / name).read_bytes()).hexdigest() == sha
    check_batch(binaries)
    play = binaries / "digkiwi-play"
    decide = binaries / "digkiwi-decide"
    subprocess.run([binaries / "digkiwi-replay", PB, "--verify"], check=True)
    if legacy:
        game = json.loads(legacy.read_bytes())
        assert game["moves"] == json.loads(PB.read_bytes())["moves"]
        assert game["record"]["pieces"] == 168 and game["record"]["ds_cleared"] == 100
        print("BC-4 regenerated all 168 moves")
    _, *win = decode(gzip.decompress((NEON / f"{WIN}.jsonl.gz").read_bytes()))
    turns = compare_trace(play, win, WIN, "flux", True)
    assert sum(len(t["decision"]["inputs"]) for t in turns) == 729

    # Send scrambled requests through a persistent process. An extra preview,
    # missing Hold or an attempted seed injection must fail without poisoning it.
    samples = [turns[i] for i in (101, 1, 158, 0, 101)]
    obs = samples[0]["observation"]
    missing = {k: v for k, v in obs.items() if k != "hold"}
    invalid = [dict(obs, seed=2), dict(obs, next=obs["next"] + ["T"]), missing]
    payload = b"bad json\n" + b"".join(json.dumps(v).encode() + b"\n" for v in
                                     invalid + [s["observation"] for s in samples])
    replies = decode(subprocess.check_output([decide, "--strategy", "flux"], input=payload))
    assert [r["action"] for r in replies[:4]] == ["error"] * 4
    assert replies[4:] == [s["decision"] for s in samples]
    assert json.loads(subprocess.check_output([decide, "--bound", "1"],
                      input=json.dumps(obs).encode())) == {"action": "stop", "upper": 0}

    with ZipFile(NEON / "corrected.zip") as archive:
        for i, arm in [(0, "flux"), (0, "kite"), (0, "tilt"), (92, "tilt")]:
            old = decode(gzip.decompress(archive.read(f"corrected-{i:03}-{arm}.jsonl.gz")))
            compare_trace(play, old, old[-1]["seed"], arm)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("requires assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", type=Path)
    parser.add_argument("--legacy", type=Path, help="fresh BC-4 102015 replay")
    args = parser.parse_args()
    check(args.binaries.resolve(), args.legacy)

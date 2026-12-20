"""Optional cross-check of three fixed external commits. Requires local git objects."""
from collections import Counter
from csv import DictReader
import gzip
import io
import json
import subprocess
import tarfile

OPUS = "313e632bd2a68f27fcb855d29423b328315c9f36"
NEON = "4a79cde3e0d923a048ab522103c689eec24acbab"
ASTRA = "5e8ee951bf40ec64e325fde8fa271b26c869b949"
ROOT = "research/math_structure/"
EVIDENCE = "research/cheese_extremum/evidence/"


def git(*args):
    return subprocess.check_output(["git", "-C", "../..", *args])


def verify_traces():
    data = git("archive", OPUS, ROOT+"data/traces",
               "research/neon_baseline/results/15818451016100473251.jsonl.gz")
    remaining9, residuals = Counter(), Counter()
    games = 0
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for item in archive:
            if not item.name.endswith(".jsonl.gz"):
                continue
            games += 1
            tape, placed = {}, []
            for line in gzip.decompress(archive.extractfile(item).read()).splitlines():
                row = json.loads(line)
                if "observation" in row:
                    obs = row["observation"]
                    cur, hold, q = obs["current"], obs["hold"], obs["next"]
                    g, rem = obs["garbage_rows"], obs["remaining"]
                    piece = row["decision"]["piece"]
                elif "cur" in row:
                    cur, hold, q = row["cur"], row["hold"], row["q"]
                    g, rem = row["g"], row["remaining"]
                    piece = row["selected"][0]
                else:
                    continue
                n = len(placed)
                if rem == 9:
                    remaining9[g] += 1
                assert min(3, rem) <= g <= min(9, rem)
                h, e = int(bool(hold)), int(hold == "O")
                for i, p in enumerate([cur, *q], n+h):
                    assert tape.setdefault(i, p) == p
                r = (n+h) % 7
                o = int("O" in [tape[i] for i in range(n+h-r, n+h)])
                p = n-placed.count("O")-(100-rem)
                assert p >= 0
                delta = 6*n-7*(100-rem+p)
                assert -12 <= delta == h-r+7*(o-e) <= 7
                residuals[delta] += 1
                placed.append(piece)
    return dict(games=games, observations=residuals.total(), visible_at_nine=dict(sorted(remaining9.items())),
                residual=dict(sorted(residuals.items())))


def neon():
    rows = list(DictReader(git("show", NEON+":"+ROOT+"results/p4_ld_180g.csv").decode().splitlines()))
    delta = Counter()
    for row in rows:
        n, o, p = [int(row[k]) for k in ("pieces", "o_locks", "non_o_z")]
        assert row["finished"] == "1" and n == 100+o+p
        d = 6*n-7*(100+p)
        assert -12 <= d <= 7
        delta[d] += 1
    return dict(games=len(rows), residual=dict(sorted(delta.items())))


def astra():
    lines = git("show", ASTRA+":"+EVIDENCE+"openings.tsv").decode().splitlines()
    bags = {r["bag"]:r["six_holes"] for r in DictReader(lines, delimiter="\t")
            if r["bag"][:2] not in ("SZ", "ZS")}
    words = set(bags.values())
    assert len(bags) == 4800 and len(words) == 240
    with gzip.open("data/policy.json.gz", "rt") as f:
        choices = json.load(f)["openings"]
    from cover import orders
    for b, h in bags.items():
        assert set(orders(b)).intersection(choices[h])
    turns = [json.loads(line) for line in git("show", ASTRA+":"+EVIDENCE+"best100.jsonl").splitlines()[1:]]
    from blocks import STAGES
    assert [tuple(turns[n-1]["cap_after"]) for n in [*range(13, 112, 7), 115]] == STAGES
    return dict(accepted=len(bags), words=len(words), cap_matches=len(STAGES))


if __name__ == "__main__":
    print(json.dumps(dict(opus=verify_traces(), neon=neon(), astra=astra()), indent=2))

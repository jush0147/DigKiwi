"""Bounded grounded-placement relaxation on genuine no-refill tails."""
import gzip
import json
from functools import lru_cache
from pathlib import Path
from time import process_time_ns

out = Path(__file__).resolve().parent
repo = out.parents[1]
full = 1023

def templates(coords):
    shapes = set()
    for _ in range(4):
        low, left = min(r for r, c in coords), min(c for r, c in coords)
        shapes.add(tuple(sorted((r-low, c-left) for r, c in coords)))
        coords = [(c, -r) for r, c in coords]
    return sorted(shapes)

minos = json.loads((repo / "support/guideline.json").read_text())["minos"]
shapes = {p: templates(m["coords"]) for p, m in minos.items()}

def placements(board, g, p, prep):
    height = len(board)
    for cells in shapes[p]:
        width = max(c for r, c in cells) + 1
        for x in range(11-width):
            # A connected tetromino can only enter the uppermost garbage hole.
            for y in range(g-1, height+1 if prep else g):
                coords = [(y+r, x+c) for r, c in cells]
                def occupied(r, c):
                    return r < 0 or (r < height and board[r] & (1 << c))
                if any(occupied(r, c) for r, c in coords):
                    continue
                if not any(occupied(r-1, c) for r, c in coords):
                    continue
                rows = list(board) + [0] * max(0, coords[-1][0]+1-height)
                for r, c in coords:
                    rows[r] |= 1 << c
                dig = int(rows[g-1] == full)
                if dig or prep:
                    yield tuple(row for row in rows if row != full), g-dig

def feasible(board, g, source, hold, budget):
    start = process_time_ns()
    @lru_cache(None)
    def search(b, remaining, i, h):
        if remaining == 0:
            return True
        spare = budget-i-remaining
        if spare < 0:
            return False
        cur = source[i]
        choices = [(cur, h)] if h == cur else [(cur, h), (h, cur)]
        for p, next_hold in choices:
            for child, left in placements(b, remaining, p, spare):
                if search(child, left, i+1, next_hold):
                    return True
        return False
    possible = search(board, g, 0, hold)
    info = search.cache_info()
    search.cache_clear()
    return possible, info.misses, info.hits, (process_time_ns()-start)//1000

def main():
    records = []
    for index in range(8):
        src = repo / f"research/zero_local/raw/{index}-A.jsonl.gz"
        header, *turns, end = map(json.loads, gzip.decompress(src.read_bytes()).splitlines())
        assert end["status"] == "finish"
        for g in range(1, 7):
            t = next(r for r in turns if r["remaining"] == g)
            assert t["g"] == g and t["hold"] and t["terminal"]
            board = list(t["rows"])
            while board[-1] == 0:
                board.pop()
            assert all(row.bit_count() == 9 for row in board[:g])
            assert all(a != b for a,b in zip(board[:g-1],board[1:g]))
            assert all(cell == " " for cell in t["deadline"])
            source = t["cur"] + "".join(t["q"])
            replay = turns[t["turn"]:]
            # At these low board heights the spawn after the terminal dig
            # cannot collide with the deadline, for any next piece.
            peak = max(max(i+1 for i,row in enumerate(r["rows"]) if row) for r in replay)
            upper = len(replay) if len(replay) <= 6 and peak+4 < 19 else None
            witness = [r["path"] for r in replay] if upper else None
            if witness:
                h = t["hold"]
                for i, step in enumerate(replay):
                    assert step["cur"] == source[i] and step["hold"] == h
                    swapped = step["path"].startswith("[Hold")
                    assert step["path"].count("Hold") == int(swapped)
                    played = h if swapped else source[i]
                    if swapped:
                        h = source[i]
                    before = tuple(step["rows"][:max(j+1 for j,v in enumerate(step["rows"]) if v)])
                    options = placements(before, step["g"], played, True)
                    if i+1 == upper:
                        assert any(left == 0 for _,left in options)
                    else:
                        nxt = replay[i+1]
                        after = tuple(nxt["rows"][:max(j+1 for j,v in enumerate(nxt["rows"]) if v)])
                        assert (after, nxt["g"]) in options
            lower = g
            probes = []
            for cap in range(g, min(6,g+1)+1):
                # Exclude clipping at y>=20 for *all* relaxed branches.
                if g + max(3,len(board)-g) + 4*(cap-g) >= 19:
                    break
                ok, states, hits, us = feasible(tuple(board),g,source,t["hold"],cap)
                assert upper is None or cap < upper or ok
                if not ok:
                    lower = cap+1
                probes.append(dict(cap=cap, geometry=ok, states=states, hits=hits, cpu_us=us,
                                   status="PROVED-UNSAT" if not ok else
                                   "FOUND" if upper is not None and upper <= cap else "UNKNOWN"))
                if ok:
                    break
            assert upper is None or lower <= upper
            records.append(dict(index=index, seed=header["args"][0], turn=t["turn"], g=g,
                                cap_height=len(board)-g, lower=lower, upper=upper,
                                certified=lower==upper, witness=witness, probes=probes))
    (out/"results.json").write_text(json.dumps(records,indent=2)+"\n")

if __name__ == "__main__":
    main()

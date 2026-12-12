"""Check model deltas, mass balance and profile flags on archived H8 games."""
from collections import Counter
import json
from run import DATA, e, models


def check_models():
    models()
    original = e.BASE.read_text().splitlines()
    mean, inv = [list(map(float, original[i].split())) for i in (1, 2)]
    for arm, k in e.PLAN["fit"]["strengths"].items():
        new = (DATA / (arm + ".txt")).read_text().splitlines()
        assert [i for i, (a, b) in enumerate(zip(original, new, strict=True)) if a != b] == [3, 5]
        w = [float(b)-float(a) for a, b in zip(original[5].split(), new[5].split(), strict=True)]
        assert [j for j, x in enumerate(w) if x] == [1, 3]
        for g in range(10):
            for stack in range(101):
                delta = float(new[3])-float(original[3]) + sum(
                    (x-mean[j])*inv[j]*w[j] for j, x in [(1,g), (3,stack)])
                assert abs(delta - k*(stack-g-10)) < 1e-5


def check_games(phase, seen):
    results = {}
    sources = set()
    for game in e.load(DATA / (phase + ".jsonl.gz")):
        sources.add(game["seed"])
        _, _, rot, holds = e.audit_game(game)
        turns = game["turns"]
        stats = results.setdefault(game["task"]+"_"+game["arm"], Counter())
        stats.update(games=1, rotations_incl_prefix=rot, empty_holds_incl_prefix=holds)
        start = sum(c in "IOTSZJL" for row in turns[0]["before"]["board_bottom_up"] for c in row)
        dug = ordinary = 0
        for i, turn in enumerate(turns, 1):
            assert not turn["before"]["deadline"].strip() and turn["added"] == 0
            dug += turn["dug"]
            ordinary += turn["lines"] - turn["dug"]
            stack = turn["ordinary_cells_after"]
            assert stack - (9-dug) == start - 9 + 4*i - 10*ordinary
            searches = turn["performance"]["searches"]
            assert len(searches) == 1
            b = searches[0]["branches"]
            assert b["actual_remaining"] == b["planned_remaining"] == turn["before"]["garbage"]
            assert not b["dedicated_endgame"] and not b["wide_endgame"] and b["beam_width"] == 80
            stats.update(locks=1, pimc=int(b["root_pimc_worlds"] > 0))
            for key in ([str(i)] if i in (5, 10) else []) + (["final"] if i == len(turns) else []):
                stats.update({key+"_n":1, key+"_ordinary":ordinary, key+"_stack":stack, key+"_dug":dug})
    assert not sources & seen
    seen.update(sources)
    if phase == "heldout":
        pairs = {}
        for game in e.load(DATA / "heldout.jsonl.gz"):
            pairs.setdefault(game["seed"], {})[game["arm"]] = game
        chosen = json.loads((DATA / "chosen.json").read_text())["arm"]
        for pair in pairs.values():
            a, b = pair["base"], pair[chosen]
            i = e.first_different_lock(a, b)
            if i is None:
                assert e.objective(a) == e.objective(b)
                continue
            x, y = [g["turns"][i-1] for g in (a,b)]
            assert x["before"] == y["before"]
            worlds = [str(t["performance"]["searches"][0]["branches"]["root_pimc_worlds"])
                      for t in (x,y)]
            results.setdefault("first_diff_worlds_"+"_".join(worlds), Counter()).update(
                games=1, delta=e.objective(b)-e.objective(a),
                immediate_ordinary=y["lines"]-y["dug"]-x["lines"]+x["dug"],
                immediate_dug=y["dug"]-x["dug"])
    return results


if __name__ == "__main__":
    check_models()
    seen = set()
    print(json.dumps({p:check_games(p, seen) for p in ["develop", "heldout"]}, indent=2))

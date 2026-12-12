"""Match one replayed optimal continuation to the actual root list."""
import gzip
import json
from trace import here, data, read, game, solver, run

roots = json.loads(gzip.decompress((here/"roots.json.gz").read_bytes()))


def summarize(r):
    i = r["index"]
    turn, upper = r["first_loss"]
    seed, _, base = read(i, "nine")
    t = turn-1
    if turn == r["divergence"]:
        suffix = [s["keys"] for s in read(i,r["arm"])[2][t:]]
    else:
        suffix = next(c["route"] for c in r["checks"]+r.get("retry",[])
                      if c["prefix"] == t and c["route"])
    raw = run([game,"--replay-finite-route"],dict(seed=seed, shorter=r["target"],
        prefix=[s["keys"] for s in base[:t]], suffix=suffix, export=True))
    a = json.loads(raw.splitlines()[0])
    choices = roots[str(i)][t]
    scored = sorted((c["final"],c["id"]) for c in choices if c["final"] is not None)
    means = []
    for c in choices:
        w = c["worlds"]
        if not w:
            assert c["final"] is None
            continue
        assert min(w) >= 0
        k = (len(w)+2)//3
        avg = sum(w)//len(w)
        tail = sum(sorted(w)[-k:])//k
        assert (70*avg+30*tail)//100 == c["final"]
        means.append((avg,c["id"]))
    means.sort()
    def rank(swap, rows, g):
        matches = [c for c in choices if c["swap"]==swap and c["rows"]==rows]
        if not matches:
            return None
        match = min(matches,key=lambda c:(c["final"] is None,c["final"],c["id"]))
        y, options = json.loads(run([solver,"--nine-features",here.parent/"nine.json"],
            dict(obs=base[t]["obs"], swap=swap, after_rows=rows, after_g=g)))
        score = options[y][2]
        order = (match["final"],match["id"])
        mean_rank = next((j+1 for j,(_,n) in enumerate(means) if n==match["id"]),None)
        return dict(mean_rank=mean_rank,id=match["id"], model=score, direct_rank=1+sum(o[2]<score for o in options),
                    final_rank=scored.index(order)+1 if order in scored else None, final=match["final"])
    orig = rank(base[t]["swap"],base[t]["after_rows"],base[t]["after_g"])
    alt = rank(suffix[0].startswith("[Hold"),a["rows"],a["g"])
    assert orig["final_rank"] == 1 and (not alt or orig["id"] != alt["id"])
    print(i, turn,upper,orig["direct_rank"],alt and alt["direct_rank"],alt and alt["final_rank"])
    return dict(index=i, first_loss=[turn,upper], audited_turn=turn, original=orig,
                witness=alt, action=suffix[0], candidates=len(choices), shortlisted=len(scored))


if __name__ == "__main__":
    rows = list(map(summarize,json.loads((here/"final.json").read_text())))
    (here/"ranking.json").write_text(json.dumps(rows,indent=2)+"\n")

"""Independent two-arm replication. No changes to weights or search."""
from races import here, json, weights, run_models, divergence, ProcessPoolExecutor

dest=here/"confirm"


def play(i):
    order={k:weights[k] for k in ("original","set")[::(-1)**i]}
    seed,records,games=run_models(i,"nine-setloss-confirm-v1",dest,order)
    first=divergence(games["original"],games["set"])
    print(i,records["original"]["score"],records["set"]["score"],flush=True)
    return dict(i=i,seed=seed,first_change=dict(original=first),**records)


if __name__=="__main__":
    (dest/"games").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(play,range(32)))
    (dest/"results.json").write_text(json.dumps(rows,indent=2)+"\n")

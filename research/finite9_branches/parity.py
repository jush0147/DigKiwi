"""Check the generalised lock-1 resampler against earlier seeded trajectories."""
from cohort import ex,HERE,audit_game


def parity():
    archive=ex.load(HERE.parent/"finite9_diversity/data/repeat.jsonl.gz")
    for t in ("fresh9","cap9"):
        original=next(g for g in archive if g["task"]==t and g["variant"]=="base")
        r=ex.call("game",["--9l-diversity",t,original["seed"],"base",original["suffix"]])
        audit_game(r)
        for x,y in zip(r["turns"],original["turns"],strict=True):
            assert all(x[k]==y[k] for k in ("before","inputs","after_empty_hold","lines","dug","nodes"))
        print(t,"matched",len(r["turns"]))


if __name__=="__main__":
    parity()

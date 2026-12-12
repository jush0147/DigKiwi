"""Post-hoc consistency check on actual deals, excluding the selected legacy five."""
from fit import train_pairs,ex,save,sys,DATA,check_pair
from landing import HERE

def summary(paired):
    ds=[ex.objective(y)-ex.objective(x) for x,y in paired]
    return dict(n=len(ds),changed=sum(bool(check_pair(x,y)) for x,y in paired),
                deltas=ds,paired=ex.paired_stats(ds))

if __name__=="__main__":
    trial=train_pairs("audit")
    b=[g for g in ex.load(HERE.parent/"finite9_branches/data/sampled.jsonl.gz") if g["variant"]=="base"][:24]
    sampled=list(zip(b,ex.load(DATA/"more.jsonl.gz")[5:],strict=True))
    report=dict(trial=summary(trial),sampled=summary(sampled),development=summary(trial+sampled))
    save("compare",report,sys.argv[1])
    print(report)

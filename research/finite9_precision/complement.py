"""Retrospective ceilings of stored routes, never a policy."""
from evaluate import collect, np, sys, DATA, json
from itertools import combinations


def diagnostics(c):
    base=c[:,:,0]
    alt=c[:,:,1]
    d=alt-base
    train=d[:,:16]
    subsets=list(combinations(range(16),4))
    q=(train[:,subsets].sum(axis=2)<0).mean(axis=1)
    sd=train.var(axis=1,ddof=1)
    return dict(each_draw_min=float(np.minimum(base,alt).mean()),
                fixed_min=float(min(base.mean(),alt.mean())),
                per_entry_min=float(np.minimum(base.mean(axis=1),alt.mean(axis=1)).mean()),
                identical_scores=int((d==0).all(axis=1).sum()),
                both_win=int(((d.min(axis=1)<0)&(d.max(axis=1)>0)).sum()),
                total_pairs=int(d.size), wins_ties_losses=[int(x.sum()) for x in (d<0,d==0,d>0)],
                train_noise4=float(sd.mean()/4),train_noise16=float(sd.mean()/16),
                unstable=int(((q>0)&(q<1)).sum()),
                training_disagreement_probability=float(np.where(train.sum(axis=1)<0,1-q,q).mean()))


if __name__=='__main__':
    d=diagnostics(collect(12)[0])
    print(d)
    s=json.dumps(d,indent=2)+'\n'
    path=DATA/'diagnostics.json'
    if sys.argv[1]=='write':
        path.write_text(s)
    else:
        assert path.read_text()==s

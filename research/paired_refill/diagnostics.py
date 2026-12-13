"""Exploratory repeatability. Keep the prespecified policy in assess.py fixed."""
from assess import analyze, np, DATA, sys, json, Counter


def extra(report):
    rows=report['rows']
    c=np.array([r['costs'] for r in rows])
    diff=c[:,:,:,1]-c[:,:,:,0]
    d=diff.mean(axis=2)
    a,b=d[:,0,0],d[:,1,0]
    group=a<0
    def sign(x):
        return [int((x<0).sum()),int((x==0).sum()),int((x>0).sum())]
    # For independent batches the product of the two estimates is unbiased
    # for the square of the conditional mean. No truncation at zero.
    idx=np.random.default_rng(916).integers(len(rows),size=(10000,len(rows)))
    def estimate(x):
        return [float(x.mean()),*np.percentile(x[idx].mean(axis=1),[2.5,97.5]).tolist()]
    # Average over all disjoint draws within a source, for diagnostics only.
    draws=diff.reshape(len(rows),8,3)
    def cross(j,k):
        x,y=draws[:,:,j],draws[:,:,k]
        return (x.sum(axis=1)*y.sum(axis=1)-(x*y).sum(axis=1))/56
    return dict(u_finite=estimate(cross(0,0)),u_carry=estimate(cross(0,2)),
                u_total=estimate(cross(2,2)),
                selected_finite=sign(b[group]),selected_extra10=sign(d[group,1,2]),
                not_selected_finite=sign(b[~group]),
                predicted=estimate(group*a),realized=estimate(group*b),
                continuation_only=estimate(group*(d[:,1,2]-b)),
                mean_square_signal=estimate(a*b),
                four_world_noise=estimate((a-b)**2/2),
                selected_minus_plain=estimate((group-1.)*b),
                pooled_finite=sign(diff[:,:,:,0]),
                chosen_count=report['summary']['chosen'],
                all_stage_means={s:[float(a[i::4].mean()),float(b[i::4].mean()),
                                    float(d[i::4,1,2].mean())]
                                 for i,s in enumerate([0,10,40,60])})


if __name__=='__main__':
    s=json.dumps(extra(analyze(int(sys.argv[1]))),indent=2)+'\n'
    print(s)
    f=DATA/'diagnostics.json'
    if sys.argv[2]=='write':
        f.write_text(s)
    elif sys.argv[2]=='audit':
        assert f.read_text()==s

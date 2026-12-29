from suffix import folder,choices
from persistence import main
from summarize_return import src,read,writecsv
import numpy as np
from pathlib import Path
import json,sys,csv
from tempfile import TemporaryDirectory
def records(path):
    with path.open()as f:return list(csv.DictReader(f))
def score(dst):
    first=records(dst/'letters.csv')
    with TemporaryDirectory()as tmp:
        stage=Path(tmp)
        main(stage,folder)
        recent=records(stage/'letters.csv')
        (dst/'check_pairs.csv').write_bytes((stage/'pairs.csv').read_bytes())
        report=json.loads((stage/'probe.json').read_bytes())
    mask=choices()
    assert len(mask)==39 and sum(mask)==9
    rows=[]
    for a,b,choose in zip(first,recent,mask,strict=True):
        assert all(a[x]==b[x]for x in ('i','t','p','idx','d2'))
        assert choose==int(float(a['d12'])>0)
        i,t=int(a['i']),int(a['t'])
        f=read(src/f'{i:02}.json.gz')[0][t]
        train=float(a['d12'])
        test=float(b['d12'])
        rows.append(dict(i=i,t=t,p=a['p'],n=len(f['pool']),choose=choose,train=train,test=test,
                         selected=choose*test,sign=float(np.sign(train))*test,early=(float(a['d2'])>0)*test,
                         minus=(train<0)*test,same=int(np.sign(train)==np.sign(test))))
    origins=sorted({v['i']for v in rows})
    labels=sorted({(v['i'],v['t'])for v in rows})
    assert len(origins)==13 and len(labels)==19
    ids=np.random.default_rng(359158).integers(13,size=(10000,13))
    def estimate(key,by_window=False):
        # Each response is an integer difference divided by 12, and the
        # reveal counts divide 420. Keep resampled sums exact through zero.
        scale=12*(420 if by_window else 1)
        totals=np.array([sum(round(12*z[key])*(420//z['n'] if by_window else 1)
                             for z in rows if z['i']==i)for i in origins],dtype=np.int64)
        counts=np.array([sum(x==i for x,y in labels)if by_window else sum(z['i']==i for z in rows)for i in origins])
        counts=counts*scale
        ratios=totals[ids].sum(1)/counts[ids].sum(1)
        return dict(mean=float(totals.sum()/counts.sum()),ci95=np.quantile(ratios,[.025,.975]).tolist(),
                    leave_one_out=[float(x)for x in (totals.sum()-totals)/(counts.sum()-counts)])
    res={k:estimate(k)for k in ('selected','test','sign','early','minus')}
    res.update(weights=estimate('selected',True),all_weights=estimate('test',True),
               chosen=sum(mask),second_locks=report['checked'],cells=39,pairs=468,
               returns=report['joins'],selected_starts=len({v['i']for v in rows if v['choose']}),
               selected_signs=[sum(v['choose']for v in rows if np.sign(v['test'])==s)for s in (1,0,-1)])
    writecsv(dst/'check_letters.csv',rows)
    (dst/'confirmation.json').write_text(json.dumps(res,indent=2)+'\n')
    print('locked selection',res['selected']['mean'],res['selected']['ci95'])
if __name__=='__main__':score(Path(sys.argv[1]))

"""Aggregate search costs by original source, with a paired cluster bootstrap."""
from bench import *
import csv,io


def values(split,i):
    d=json.load(gzip.open(DATA/f'{split}{i}.json.gz'))
    audit(d)
    return d


def totals(runs):
    c=Counter()
    for r in runs:
        c[r['mode']]+=r['ns']
    return c


def estimate(rows,baseline):
    def reduction(sample):
        return 1-sum(r['L'] for r in sample)/sum(r[baseline] for r in sample)
    rng=random.Random(13982002)
    boots=sorted(reduction(rng.choices(rows,k=len(rows))) for _ in range(20000))
    return dict(base=baseline,n=len(rows),saving=reduction(rows),
                pooled_base=sum(r[baseline] for r in rows),pooled_linear=sum(r['L'] for r in rows),
                median=statistics.median(reduction([r]) for r in rows),
                lower_cost_sources=sum(r['L']<r[baseline] for r in rows),
                bootstrap95=[boots[499],boots[19499]],
                leave_one_out=[reduction(rows[:i]+rows[i+1:]) for i in range(len(rows))])


def analyze(clean):
    rows=[]
    costs=Counter()
    work=Counter()
    for split,n in [('dev',2),('val',6)]+([('clean',6)] if clean else []):
        for i in range(1,n+1):
            d=values(split,i)
            costs[split]+=d['cpu_ns']
            costs[split+'_setup']+=d['setup_ns']
            if split!='val':
                continue
            a=totals(d['runs'])
            assert set(a)==set('ALl')
            ctrl=values('clean',i) if clean else None
            row=dict(seed=d['seed'],start=len(d['prefix']),order=''.join(r['mode'] for r in d['runs']),
                     A=a['A']/1e9,L=a['L']/1e9,saving=1-a['L']/a['A'])
            if clean:
                assert stable(d['prefix'])==stable(ctrl['prefix'])
                assert stable(d['runs'][0])==stable(ctrl['runs'][0])
                row['clean']=totals(ctrl['runs'])['A']/1e9
                row['vs_clean']=1-row['L']/row['clean']
            for t in d['runs'][0]['trace']:
                work['locks']+=1
                for c in t['calls']:
                    work['searches']+=1
                    work['world_scores']+=sum(len(x[2]) for x in c['scores'])
                    work['root_count']+=len(c['scores'])
                    work['nodes']+=c['out'][2]
                    phase=c['profile']['phases'][4]
                    assert phase['phase']=='root_pimc'
                    for key in ['feature_extractions','placement_simulations','linear_evals','mlp_evals']:
                        work[key]+=phase[key]
            for name in 'AL':
                runs=[r for r in d['runs'] if r['mode']==name]
                assert len(runs)==2
                row[name+'_1'],row[name+'_2']=[r['ns']/1e9 for r in runs]
                row[name+'_pimc']=sum(c['profile']['phases'][4]['cpu_ns'] for r in runs
                                       for t in r['trace'] for c in t['calls'])/1e9
            rows.append(row)
    result=dict(timing={k:v/1e9 for k,v in costs.items()},work=work,
                paired=estimate(rows,'A'),pimc_saving=1-sum(r['L_pimc'] for r in rows)/sum(r['A_pimc'] for r in rows))
    if clean:
        result['separate_build']=estimate(rows,'clean')
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    print(buf.getvalue(),result)
    for name,s in [('sources.csv',buf.getvalue()),('summary.json',json.dumps(result,indent=2)+'\n')]:
        if '--write' in sys.argv:
            (BASE/name).write_text(s)
        elif '--preview' not in sys.argv:
            assert (BASE/name).read_text()==s


if __name__=='__main__':
    analyze('--clean' in sys.argv)

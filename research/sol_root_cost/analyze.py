"""Paired outcomes, one independent unit per original source, never per branch."""
import csv
import random
import statistics
from audit import *


def stats(x):
    if not x:
        return None
    rng=random.Random(13932002)
    samples=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(10000))
    return dict(n=len(x),mean=statistics.mean(x),median=statistics.median(x),
                below=sum(v<0 for v in x),equal=x.count(0),above=sum(v>0 for v in x),
                bootstrap95=[samples[249],samples[9749]])


def summarize(split):
    counts=audit(split)
    times=Counter()
    rows=[]
    worlds=[]
    fields=[f'{name}{n}' for n in (6,12,18) for name in ('Z','D')]
    for i in range(1,COUNTS[split]+1):
        r=json.load(gzip.open(file(split,i)))
        for k in ('bound_ns','policy_ns','eval_ns','cpu_ns','wall'):
            times[k]+=r[k]
        end=r['prefix'][-1]
        cs=end['set']
        choice=end['choice']
        row=dict(seed=r['seed'],trigger=int(bool(choice)),eligible=sum(bool(x['set']) for x in r['prefix']))
        rows.append(row)
        if not choice:
            row.update(dict.fromkeys(fields,0))
            continue
        a,c=choice
        row.update(n=end['o']['n'],r=end['o']['r'],slack=resource_margin(end['o']),
                   rank=cs[a]['rank'],L0=cs[0]['lb'],L1=cs[a]['lb'],control=c is not None,
                   strict=0)
        diffs={}
        for w in r['results']:
            values=[]
            for trace in w['arms']:
                m={}
                for n in (6,12,18):
                    m['Z'+str(n)]=trace[n-1][4]
                    m['D'+str(n)]=sum(t[3] for t in trace[:n])
                values.append(m)
            worlds.append(dict(seed=r['seed'],future=w['world'],outcomes=values))
            row['strict']+=values[1]['Z6']<cs[0]['lb']
            for prefix,j in [('base',0),('alt',1)] + ([('ctrl',2)] if c is not None else []):
                for key in fields:
                    diffs[prefix+key]=diffs.get(prefix+key,0)+values[j][key]/4
        for key in fields:
            row[key]=diffs['alt'+key]-diffs['base'+key]
            if c is not None:
                row['vs_control_'+key]=diffs['alt'+key]-diffs['ctrl'+key]
        row.update(diffs)
    triggered=[r for r in rows if r['trigger']]
    ctrl=[r for r in triggered if r['control']]
    print(split, times)
    for row in rows:
        if row['trigger']:
            print(row['seed'],row['n'],row['L0'],row['L1'],row['strict'],[row[k] for k in fields])
    out=dict(counts=counts,times=times,strict=sum(r['strict'] for r in triggered),
             all={k:stats([r[k] for r in rows]) for k in fields},
             trigger={k:stats([r[k] for r in triggered]) for k in fields},
             vs_control={k:stats([r['vs_control_'+k] for r in ctrl]) for k in fields},
             worlds=worlds)
    print('all Z18',out['all']['Z18'],'trigger Z6',out['trigger']['Z6'])
    import io
    f=io.StringIO()
    names=['seed','trigger','eligible','n','r','slack','rank','L0','L1','control','strict']+fields
    names+=sorted(set.union(*(set(row) for row in rows))-set(names))
    writer=csv.DictWriter(f,fieldnames=names,lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    for ext,content in [('csv',f.getvalue()),('json',json.dumps(out,indent=2)+'\n')]:
        path=HERE/(split+'.'+ext)
        if '--write' in sys.argv:
            path.write_text(content)
        else:
            assert path.read_text()==content


if __name__=='__main__':
    assert __debug__
    for split in COUNTS:
        summarize(split)
